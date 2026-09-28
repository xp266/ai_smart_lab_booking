from pydantic import BaseModel
from app.schemas.user import UserResponse

class LoginRequest(BaseModel):
    """登录请求的账号和密码"""
    username: str
    password: str

class LoginResponse(BaseModel):
    token: str
    user: UserResponse