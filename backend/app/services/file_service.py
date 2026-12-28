import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.common.exceptions import BusinessException
from app.config import BASE_DIR
from app.schemas.file import FileResponse

# 流式写文件的块大小 1MB
CHUNK_SIZE = 1024 * 1024

# 上传文件相关配置固定在后端，不再通过环境变量传入
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
UPLOAD_DIR = BASE_DIR / "uploads"
ALLOWED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".zip",
}


def upload_file(file: UploadFile) -> FileResponse:
    """保存上传文件，返回文件信息"""
    if not file.filename:
        raise BusinessException(message="文件名不能为空")

    original_name = os.path.basename(file.filename)
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BusinessException(message=f"不支持的文件后缀：{ext or '无'}")

    max_size_mb = MAX_FILE_SIZE // 1024 // 1024
    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise BusinessException(
            message=f"文件不能超过 {max_size_mb}MB",
            code=413,
        )
    if file.size == 0:
        raise BusinessException(message="不能上传空文件")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    disk_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / disk_name

    written = 0
    try:
        file.file.seek(0)
        with save_path.open("wb") as target:
            while chunk := file.file.read(CHUNK_SIZE):
                written += len(chunk)
                if written > MAX_FILE_SIZE:
                    raise BusinessException(
                        message=f"文件不能超过 {max_size_mb}MB",
                        code=413,
                    )
                target.write(chunk)

        # file.size 可能为 None，读完后再兜底判断一次
        if written == 0:
            raise BusinessException(message="不能上传空文件")
    except Exception:
        try:
            save_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return FileResponse(
        original_name=original_name,
        disk_name=disk_name,
        size=written,
        url=f"/uploads/{disk_name}",
    )
