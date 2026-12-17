from fastapi import APIRouter

router = APIRouter(tags=["健康检查"])


@router.get("/health")
async def health():
    """轻量存活检查，供部署平台或本地探针使用"""
    return {"status": "ok"}
