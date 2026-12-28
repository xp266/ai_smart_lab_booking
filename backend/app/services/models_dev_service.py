import asyncio
import json
import logging
import math
import os
from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit

import httpx

from app.config import BASE_DIR

logger = logging.getLogger(__name__)

# models.dev 公开价格目录，提供各供应商与模型的美金单价（每百万 token）
MODELS_DEV_URL = "https://models.dev/api.json"
CACHE_PATH = BASE_DIR / "data" / "models_dev.json"
ETAG_PATH = BASE_DIR / "data" / "models_dev.etag"

# 目录刷新间隔与首次失败后的重试间隔（秒）
REFRESH_INTERVAL = 6 * 60 * 60
RETRY_INTERVAL = 5 * 60
REQUEST_TIMEOUT = 30.0

# 无法通过接口地址确定供应商时，优先选择这些官方或常见供应商的价格
PREFERRED_PROVIDERS = (
    "openai",
    "anthropic",
    "google",
    "deepseek",
    "alibaba-cn",
    "alibaba",
    "zhipuai",
    "moonshotai-cn",
    "moonshotai",
    "xai",
    "minimax-cn",
    "minimax",
    "volcengine",
    "siliconflow-cn",
    "siliconflow",
    "mistral",
    "cohere",
    "groq",
    "cerebras",
    "togetherai",
    "deepinfra",
    "perplexity",
    "openrouter",
)

# models.dev 里部分供应商没有填写 api 字段，这里补充其默认接口域名用于匹配
DEFAULT_PROVIDER_HOSTS = {
    "api.openai.com": "openai",
    "api.anthropic.com": "anthropic",
    "generativelanguage.googleapis.com": "google",
    "api.x.ai": "xai",
    "api.groq.com": "groq",
    "api.mistral.ai": "mistral",
    "api.together.xyz": "togetherai",
    "api.deepinfra.com": "deepinfra",
    "api.cerebras.ai": "cerebras",
    "api.perplexity.ai": "perplexity",
    "api.cohere.com": "cohere",
    "api.venice.ai": "venice",
    "api.aihubmix.com": "aihubmix",
}

_MILLION = Decimal(1_000_000)
_COST_UNIT = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class PriceTier:
    """按上下文长度分档后的单价"""

    size: float
    input: float | None = None
    output: float | None = None
    cache_read: float | None = None
    reasoning: float | None = None


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """模型单价，单位为美元 / 百万 token"""

    input: float
    output: float
    cache_read: float | None = None
    reasoning: float | None = None
    tiers: tuple[PriceTier, ...] = ()


@dataclass(frozen=True, slots=True)
class _Provider:
    """价格目录中的供应商"""

    id: str
    api: str
    models: dict[str, ModelPrice | None]
    models_lower: dict[str, ModelPrice | None]


@dataclass(frozen=True, slots=True)
class _Catalog:
    """整理后的价格目录索引"""

    providers: dict[str, _Provider]
    providers_lower: dict[str, _Provider]
    providers_by_host: dict[str, list[_Provider]]
    models_by_id: dict[str, list[_Provider]]
    models_by_id_lower: dict[str, list[_Provider]]


_catalog: _Catalog | None = None
_etag: str | None = None


def _parse_number(value: object) -> float | None:
    """解析非负有限数字，非法值返回 None"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _parse_tier(item: object) -> PriceTier | None:
    """解析上下文分档单价"""
    if not isinstance(item, dict):
        return None
    tier = item.get("tier")
    if not isinstance(tier, dict):
        return None
    size = _parse_number(tier.get("size"))
    if size is None:
        return None
    if tier.get("type") not in (None, "context"):
        return None
    price = PriceTier(
        size=size,
        input=_parse_number(item.get("input")),
        output=_parse_number(item.get("output")),
        cache_read=_parse_number(item.get("cache_read")),
        reasoning=_parse_number(item.get("reasoning")),
    )
    if (
        price.input is None
        and price.output is None
        and price.cache_read is None
        and price.reasoning is None
    ):
        return None
    return price


def _parse_model_price(raw_model: dict) -> ModelPrice | None:
    """解析模型价格，缺少输入或输出单价时视为不可计费"""
    cost = raw_model.get("cost")
    if not isinstance(cost, dict):
        return None
    input_price = _parse_number(cost.get("input"))
    output_price = _parse_number(cost.get("output"))
    # 与 opencode 一致：只有输入、输出单价都存在的文本模型才参与计费
    if input_price is None or output_price is None:
        return None
    tiers: list[PriceTier] = []
    raw_tiers = cost.get("tiers")
    if isinstance(raw_tiers, list):
        tiers = [tier for item in raw_tiers if (tier := _parse_tier(item)) is not None]
    tiers.sort(key=lambda item: item.size)
    return ModelPrice(
        input=input_price,
        output=output_price,
        cache_read=_parse_number(cost.get("cache_read")),
        reasoning=_parse_number(cost.get("reasoning")),
        tiers=tuple(tiers),
    )


def _split_url(url: str | None) -> tuple[str, str]:
    """拆分接口地址，返回小写域名与去掉末尾斜杠的路径"""
    if not isinstance(url, str) or not url.strip():
        return "", ""
    text = url.strip()
    if "://" not in text:
        text = f"//{text}"
    parsed = urlsplit(text)
    return parsed.netloc.lower(), parsed.path.rstrip("/")


def _build_catalog(raw: dict) -> _Catalog:
    """把 models.dev 原始 JSON 整理成便于查询的索引"""
    providers: dict[str, _Provider] = {}
    providers_by_host: dict[str, list[_Provider]] = defaultdict(list)
    models_by_id: dict[str, list[_Provider]] = defaultdict(list)
    models_by_id_lower: dict[str, list[_Provider]] = defaultdict(list)

    for provider_id, raw_provider in raw.items():
        if not isinstance(raw_provider, dict):
            continue
        models: dict[str, ModelPrice | None] = {}
        raw_models = raw_provider.get("models")
        if isinstance(raw_models, dict):
            for model_id, raw_model in raw_models.items():
                if not isinstance(model_id, str) or not isinstance(raw_model, dict):
                    continue
                models[model_id] = _parse_model_price(raw_model)
        api = raw_provider.get("api")
        provider = _Provider(
            id=str(provider_id),
            api=api if isinstance(api, str) else "",
            models=models,
            models_lower={key.lower(): value for key, value in models.items()},
        )
        providers[provider.id] = provider
        host, _ = _split_url(provider.api)
        if host and "$" not in host:
            providers_by_host[host].append(provider)
        for model_id in models:
            models_by_id[model_id].append(provider)
            models_by_id_lower[model_id.lower()].append(provider)

    for host, provider_id in DEFAULT_PROVIDER_HOSTS.items():
        provider = providers.get(provider_id)
        if provider is not None:
            providers_by_host[host].append(provider)

    return _Catalog(
        providers=providers,
        providers_lower={key.lower(): value for key, value in providers.items()},
        providers_by_host=dict(providers_by_host),
        models_by_id=dict(models_by_id),
        models_by_id_lower=dict(models_by_id_lower),
    )


def _model_candidates(model: str) -> list[str]:
    """生成模型名的等价写法，兼容 models/ 前缀与 -latest 后缀"""
    if not isinstance(model, str):
        return []
    text = model.strip()
    if not text:
        return []
    values = [text]
    if text.lower().startswith("models/"):
        values.append(text[len("models/") :])
    for value in list(values):
        if value.lower().endswith("-latest") and len(value) > len("-latest"):
            values.append(value[: -len("-latest")])
    candidates: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not value or value.lower() in seen:
            continue
        seen.add(value.lower())
        candidates.append(value)
    return candidates


def _lookup_model(provider: _Provider, model: str) -> tuple[bool, ModelPrice | None]:
    """在供应商下查找模型，返回是否命中以及单价"""
    if model in provider.models:
        return True, provider.models[model]
    lowered = model.lower()
    if lowered in provider.models_lower:
        return True, provider.models_lower[lowered]
    return False, None


def _lookup_provider_candidates(
    provider: _Provider, candidates: list[str]
) -> tuple[bool, ModelPrice | None]:
    """在单个供应商下依次尝试模型名的所有写法"""
    prefix = f"{provider.id}/".lower()
    for candidate in candidates:
        found, price = _lookup_model(provider, candidate)
        if found:
            return True, price
        if candidate.lower().startswith(prefix) and len(candidate) > len(prefix):
            found, price = _lookup_model(provider, candidate[len(prefix) :])
            if found:
                return True, price
    return False, None


def _providers_for_url(catalog: _Catalog, base_url: str | None) -> list[_Provider]:
    """按接口地址找出可能的供应商，路径匹配度高的排在前面"""
    host, path = _split_url(base_url)
    if not host:
        return []
    candidates = catalog.providers_by_host.get(host)
    if not candidates:
        return []

    def score(provider: _Provider) -> int:
        _, provider_path = _split_url(provider.api)
        if provider_path and path:
            if provider_path == path:
                return 3
            if path.startswith(f"{provider_path}/") or provider_path.startswith(
                f"{path}/"
            ):
                return 2
        return 1

    return sorted(candidates, key=lambda item: (-score(item), item.id))


def _pick_provider(
    items: list[tuple[_Provider, ModelPrice]],
) -> tuple[_Provider, ModelPrice]:
    """多个供应商都有同一模型时，优先选官方或常见供应商"""
    by_id = {provider.id: (provider, price) for provider, price in items}
    for provider_id in PREFERRED_PROVIDERS:
        if provider_id in by_id:
            return by_id[provider_id]
    return sorted(items, key=lambda item: item[0].id)[0]


def _resolve_price(
    catalog: _Catalog, model: str, base_url: str | None
) -> tuple[bool, ModelPrice | None]:
    """解析模型对应的单价，返回是否找到模型以及单价"""
    candidates = _model_candidates(model)
    if not candidates:
        return False, None

    # 1. 先按 LLM_BASE_URL 匹配供应商，再在该供应商里查模型
    for provider in _providers_for_url(catalog, base_url):
        found, price = _lookup_provider_candidates(provider, candidates)
        if found:
            return True, price

    # 2. 兼容 "provider/model" 写法，例如 openai/gpt-4o
    for candidate in candidates:
        if "/" not in candidate:
            continue
        prefix, rest = candidate.split("/", 1)
        provider = catalog.providers.get(prefix) or catalog.providers_lower.get(
            prefix.lower()
        )
        if provider is None:
            continue
        found, price = _lookup_provider_candidates(provider, _model_candidates(rest))
        if found:
            return True, price

    # 3. 无法确定供应商时，按模型名全局查找
    for candidate in candidates:
        providers = catalog.models_by_id.get(
            candidate
        ) or catalog.models_by_id_lower.get(candidate.lower())
        if not providers:
            continue
        priced: list[tuple[_Provider, ModelPrice]] = []
        for provider in providers:
            found, price = _lookup_model(provider, candidate)
            if found and price is not None:
                priced.append((provider, price))
        if priced:
            return True, _pick_provider(priced)[1]
    return False, None


def _calculate_cost(
    price: ModelPrice,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int,
    reasoning_tokens: int,
) -> Decimal:
    """按单价与 token 用量计算费用，返回美元金额"""
    input_tokens = max(0, int(input_tokens))
    output_tokens = max(0, int(output_tokens))
    cached_tokens = max(0, int(cached_tokens))
    reasoning_tokens = max(0, int(reasoning_tokens))

    input_price = price.input
    output_price = price.output
    cache_read_price = price.cache_read
    reasoning_price = price.reasoning
    # 上下文长度超过分档阈值后，用更高档位的价格覆盖对应字段
    for tier in price.tiers:
        if input_tokens <= tier.size:
            break
        if tier.input is not None:
            input_price = tier.input
        if tier.output is not None:
            output_price = tier.output
        if tier.cache_read is not None:
            cache_read_price = tier.cache_read
        if tier.reasoning is not None:
            reasoning_price = tier.reasoning

    # 目录里没有缓存读取价时按普通输入价计费，缺少推理价时按输出价计费
    cache_price = cache_read_price if cache_read_price is not None else input_price
    if reasoning_price is None:
        reasoning_price = output_price
    uncached_input = max(0, input_tokens - cached_tokens)
    visible_output = max(0, output_tokens - reasoning_tokens)
    cost = (
        Decimal(uncached_input) * Decimal(str(input_price))
        + Decimal(cached_tokens) * Decimal(str(cache_price))
        + Decimal(visible_output) * Decimal(str(output_price))
        + Decimal(reasoning_tokens) * Decimal(str(reasoning_price))
    ) / _MILLION
    return cost.quantize(_COST_UNIT, rounding=ROUND_HALF_UP)


def estimate_cost(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int = 0,
    reasoning_tokens: int = 0,
    base_url: str | None = None,
) -> Decimal | None:
    """按 models.dev 价格目录估算单次调用费用，未匹配到单价时返回 None"""
    catalog = _catalog
    if catalog is None:
        return None
    found, price = _resolve_price(catalog, model, base_url)
    if not found or price is None:
        return None
    return _calculate_cost(
        price,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_tokens=cached_tokens,
        reasoning_tokens=reasoning_tokens,
    )


def _parse_catalog_bytes(content: bytes) -> _Catalog:
    """解析价格目录 JSON 字节并建立索引"""
    raw = json.loads(content)
    if not isinstance(raw, dict) or not raw:
        raise ValueError("models.dev 价格目录为空或格式不正确")
    return _build_catalog(raw)


def _read_etag() -> str | None:
    try:
        etag = ETAG_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return etag or None


def _write_cache(content: bytes, etag: str | None) -> None:
    """先写临时文件再替换，避免进程中断留下损坏的缓存"""
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = CACHE_PATH.with_name(f"{CACHE_PATH.name}.tmp")
    temp_path.write_bytes(content)
    os.replace(temp_path, CACHE_PATH)
    if etag:
        ETAG_PATH.write_text(etag, encoding="utf-8")
    else:
        ETAG_PATH.unlink(missing_ok=True)


def load_cache() -> bool:
    """启动时加载上次保存的价格目录，没有缓存或缓存损坏时返回 False"""
    global _catalog, _etag
    if not CACHE_PATH.exists():
        return False
    try:
        catalog = _parse_catalog_bytes(CACHE_PATH.read_bytes())
    except Exception:
        logger.warning("读取 models.dev 价格目录缓存失败", exc_info=True)
        return False
    _catalog = catalog
    _etag = _read_etag()
    logger.info("已加载 models.dev 价格目录：%d 个供应商", len(catalog.providers))
    return True


async def refresh() -> None:
    """从 models.dev 拉取最新价格目录并更新内存与本地缓存"""
    global _catalog, _etag
    headers = {"User-Agent": "ai-smart-lab-booking"}
    if _etag:
        headers["If-None-Match"] = _etag
    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT, follow_redirects=True
    ) as client:
        response = await client.get(MODELS_DEV_URL, headers=headers)
        if response.status_code == 304:
            return
        response.raise_for_status()
        etag = response.headers.get("etag")
        content = response.content
    catalog = await asyncio.to_thread(_parse_catalog_bytes, content)
    _catalog = catalog
    _etag = etag
    try:
        await asyncio.to_thread(_write_cache, content, etag)
    except OSError:
        logger.warning("写入 models.dev 价格目录缓存失败", exc_info=True)
    logger.info("models.dev 价格目录已更新：%d 个供应商", len(catalog.providers))


async def run_refresh_loop() -> None:
    """后台任务：启动时立即刷新价格目录，之后定时增量刷新"""
    while True:
        try:
            await refresh()
        except Exception as exc:
            logger.warning("刷新 models.dev 价格目录失败：%s", exc)
            interval = RETRY_INTERVAL
        else:
            interval = REFRESH_INTERVAL
        await asyncio.sleep(interval)
