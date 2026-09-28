import bcrypt

# bcrypt 对输入密码的限制：超过 72 字节会直接抛 ValueError
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    """对密码加密"""
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("密码过长")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    """验证密码的有效性"""
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        # 超过上限必然无法匹配
        return False
    try:
        return bcrypt.checkpw(raw, hashed_password.encode("utf-8"))
    except ValueError:
        # 哈希串格式非法时视为不匹配
        return False