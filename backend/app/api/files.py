import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from app.common.exceptions import BusinessException
from app.common.response import Response
from app.config import settings
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.file import FileResponse

router = APIRouter(prefix="/api/files", tags=["文件管理"])

# 流式写文件的块大小
CHUNK_SIZE = 1024 * 1024


@router.post("/upload", response_model=Response)
def upload(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
):
    """上传文件，返回可直接访问的相对 URL。

    仅登录用户可以上传；文件名由服务端生成，避免路径穿越和重名。
    """
    if not file.filename:
        raise BusinessException(message="文件名不能为空")

    original_name = os.path.basename(file.filename)
    ext = Path(original_name).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise BusinessException(message=f"不支持的文件后缀：{ext or '无'}")

    max_size_mb = settings.MAX_FILE_SIZE // 1024 // 1024
    if file.size is not None and file.size > settings.MAX_FILE_SIZE:
        raise BusinessException(
            message=f"文件不能超过 {max_size_mb}MB",
            code=413,
        )
    if file.size == 0:
        raise BusinessException(message="不能上传空文件")

    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    disk_name = f"{uuid.uuid4().hex}{ext}"
    save_path = settings.UPLOAD_DIR / disk_name

    written = 0
    try:
        file.file.seek(0)
        with save_path.open("wb") as target:
            while chunk := file.file.read(CHUNK_SIZE):
                written += len(chunk)
                if written > settings.MAX_FILE_SIZE:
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

    return Response.success(
        message="上传成功",
        data=FileResponse(
            original_name=original_name,
            disk_name=disk_name,
            size=written,
            url=f"/uploads/{disk_name}",
        ),
    )
