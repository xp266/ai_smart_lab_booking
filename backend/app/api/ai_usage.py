from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin
from app.models.user import User
from app.services import ai_usage_service

router = APIRouter(prefix="/api/ai/usage", tags=["AI 用量流水接口"])


@router.get("/list", response_model=Response)
async def get_usage_page_list(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    start_date: str | None = Query(default=None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(default=None, description="结束日期 YYYY-MM-DD"),
    user_key_words: str | None = Query(default=None, description="账号或姓名关键字"),
    status: int | None = Query(
        default=None,
        ge=0,
        le=3,
        description="状态：0-处理中，1-成功，2-失败，3-已中断",
    ),
    cache_hit: bool | None = Query(default=None, description="是否发生缓存命中"),
    model: str | None = Query(default=None, description="模型名称"),
    current_admin: User = Depends(get_current_admin),
):
    """获取 AI 用量流水分页列表，仅管理员可访问"""
    res = await ai_usage_service.get_usage_page_list(
        db,
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        user_key_words=user_key_words,
        status=status,
        cache_hit=cache_hit,
        model=model,
    )
    return Response.success(data=res)


@router.get("/stats", response_model=Response)
async def get_usage_stats(
    db: AsyncSession = Depends(get_db),
    start_date: str | None = Query(default=None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(default=None, description="结束日期 YYYY-MM-DD"),
    user_key_words: str | None = Query(default=None, description="账号或姓名关键字"),
    status: int | None = Query(
        default=None,
        ge=0,
        le=3,
        description="状态：0-处理中，1-成功，2-失败，3-已中断",
    ),
    cache_hit: bool | None = Query(default=None, description="是否发生缓存命中"),
    model: str | None = Query(default=None, description="模型名称"),
    current_admin: User = Depends(get_current_admin),
):
    """获取 AI 用量统计，仅管理员可访问"""
    res = await ai_usage_service.get_usage_stats(
        db,
        start_date=start_date,
        end_date=end_date,
        user_key_words=user_key_words,
        status=status,
        cache_hit=cache_hit,
        model=model,
    )
    return Response.success(data=res)


@router.get("/models", response_model=Response)
async def get_usage_models(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """获取流水里出现过的模型名称，用于筛选项"""
    res = await ai_usage_service.get_usage_models(db)
    return Response.success(data=res)


@router.get("/{log_id}", response_model=Response)
async def get_usage_detail(
    log_id: int,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """获取单条 AI 用量流水详情，仅管理员可访问"""
    res = await ai_usage_service.get_usage_detail(db, log_id)
    return Response.success(data=res)
