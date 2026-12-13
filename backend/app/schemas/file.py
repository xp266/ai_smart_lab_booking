from pydantic import BaseModel


class FileResponse(BaseModel):
    """上传成功后返回的文件信息。"""

    original_name: str
    disk_name: str
    size: int
    url: str
