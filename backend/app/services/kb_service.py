from __future__ import annotations

import hashlib
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from app.config import BASE_DIR, settings

if TYPE_CHECKING:
    from chromadb.api.models.Collection import Collection

logger = logging.getLogger(__name__)

KB_DIR = BASE_DIR / "data" / "kb"
CHROMA_DIR = BASE_DIR / "data" / "chroma"
COLLECTION_NAME = "lab_kb"

# 低于该相关度的检索结果丢弃，避免把无关资料塞给模型
MIN_SCORE = 0.62
# 先多查一些候选，再按阈值过滤
CANDIDATE_LIMIT = 5
# 最多返回给模型的资料篇数，控制上下文长度
TOP_K = 2

_collection: Collection | None = None
_init_lock = threading.Lock()


@dataclass(frozen=True)
class SearchResult:
    """一次知识库检索的结果与命中的文档名"""

    content: str
    sources: list[str]


def _resolve_model_path() -> str:
    """本地模型目录存在时按 backend 根目录解析，否则当模型名从 HuggingFace 下载"""
    raw = (settings.KB_MODEL_PATH or "").strip() or "BAAI/bge-small-zh-v1.5"
    path = Path(raw).expanduser()
    if not path.is_absolute() and (BASE_DIR / path).exists():
        return str((BASE_DIR / path).resolve())
    return raw


def _knowledge_fingerprint() -> str:
    """按向量模型、知识库文件名与内容计算指纹，变化后启动时自动重建索引"""
    digest = hashlib.sha256()
    digest.update(_resolve_model_path().encode("utf-8"))
    digest.update(b"\0")
    if KB_DIR.exists():
        for path in sorted(KB_DIR.glob("*.md")):
            digest.update(path.name.encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def _load_documents(col: Collection) -> int:
    """把 data/kb 下的 markdown 整篇导入向量库，返回导入篇数"""
    docs: list[str] = []
    ids: list[str] = []
    metas: list[dict[str, str]] = []
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        docs.append(text)
        ids.append(path.stem)
        metas.append({"source": path.name})
    if docs:
        col.add(ids=ids, documents=docs, metadatas=metas)
    return len(docs)


def get_collection() -> Collection:
    """获取向量库集合，首次访问或知识库变化时自动建立/重建索引"""
    global _collection
    if _collection is not None:
        return _collection
    with _init_lock:
        if _collection is not None:
            return _collection
        # 延迟导入 chromadb：后端启动时先监听端口，把向量库初始化交给后台预热
        import chromadb
        from chromadb.config import Settings as ChromaSettings
        from chromadb.utils import embedding_functions

        KB_DIR.mkdir(parents=True, exist_ok=True)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=_resolve_model_path(),
            normalize_embeddings=True,
        )
        client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        col = client.get_or_create_collection(
            name=COLLECTION_NAME, embedding_function=embedding_fn
        )
        fingerprint = _knowledge_fingerprint()
        if col.count() > 0 and (col.metadata or {}).get("kb_hash") != fingerprint:
            # 知识库文件被修改或增删，删掉旧集合重新导入
            client.delete_collection(COLLECTION_NAME)
            col = client.get_or_create_collection(
                name=COLLECTION_NAME, embedding_function=embedding_fn
            )
        if col.count() == 0:
            count = _load_documents(col)
            logger.info("知识库已导入 %d 篇文档", count)
        if col.count() > 0:
            col.modify(metadata={"kb_hash": fingerprint})
        _collection = col
        return col


def warmup() -> None:
    """服务启动时预热，提前加载向量模型并触发一次检索，避免首个请求超时"""
    col = get_collection()
    if col.count() > 0:
        col.query(query_texts=["预热"], n_results=1)


def search_with_sources(query: str) -> SearchResult:
    """按语义相似度检索知识库，返回拼好的相关内容和命中的文档名"""
    query = (query or "").strip()
    if not query:
        return SearchResult(content="", sources=[])
    col = get_collection()
    total = col.count()
    if total == 0:
        return SearchResult(content="", sources=[])
    result = col.query(query_texts=[query], n_results=min(CANDIDATE_LIMIT, total))
    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    hits: list[tuple[float, str, str]] = []
    for doc, meta, distance in zip(docs, metas, distances):
        # Chroma 返回距离，换算成 0~1 的相关度，越大越相关
        score = 1 / (1 + float(distance))
        if score < MIN_SCORE:
            continue
        source = (meta or {}).get("source") or ""
        hits.append((score, source, f"[{source}]\n{doc}"))
    hits.sort(key=lambda item: item[0], reverse=True)
    selected = hits[:TOP_K]
    logger.debug("知识库检索 query=%r 候选=%d 命中=%d", query, len(docs), len(selected))
    return SearchResult(
        content="\n\n".join(item[2] for item in selected),
        sources=[item[1] for item in selected],
    )


def search(query: str) -> str:
    """按语义相似度检索知识库，返回拼好的相关资料，没有命中返回空字符串"""
    return search_with_sources(query).content
