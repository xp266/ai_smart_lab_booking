from fastapi import APIRouter, Depends, File, UploadFile

from app.common.response import Response
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services import file_service

router = APIRouter(prefix="/api/files", tags=["文件管理"])


@router.post("/upload", response_model=Response)
def upload(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
):
    """上传文件，返回可直接访问的相对 URL"""
    data = file_service.upload_file(file)
    return Response.success(message="上传成功", data=data)
