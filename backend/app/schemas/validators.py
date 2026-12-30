"""请求模型中复用的字段校验函数。"""

from app.utils.password import MAX_PASSWORD_BYTES


def strip_text(value: object) -> object:
    """去除字符串首尾空白，非字符串原样返回。"""
    return value.strip() if isinstance(value, str) else value


def empty_to_none(value: object) -> object:
    """空白字符串视为未填写，统一转为 None。"""
    if isinstance(value, str) and not value.strip():
        return None
    return value


def strip_to_none(value: object) -> object:
    """去除首尾空白，空白字符串转为 None。"""
    if isinstance(value, str):
        return value.strip() or None
    return value


def check_password_bytes(value: str) -> str:
    """bcrypt 最长 72 字节，中文密码按 UTF-8 字节数校验。"""
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"密码过长，UTF-8 编码后最多 {MAX_PASSWORD_BYTES} 字节")
    return value
