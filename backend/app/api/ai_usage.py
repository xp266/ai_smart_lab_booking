from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin
from app.models.user import User
from app.schemas.ai import UsageFilterQuery, UsagePageQuery
from app.services.agent import usage_service as ai_usage_service

router = APIRouter(prefix="/api/ai/usage", tags=["AI 用量流水接口"])


@router.get("/list", response_model=Response)
async def get_usage_page_list(
    query: Annotated[UsagePageQuery, Query()],
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """获取 AI 用量流水分页列表，仅管理员可访问"""
    params = query.model_dump()
    page = params.pop("page")
    page_size = params.pop("page_size")
    res = await ai_usage_service.get_usage_page_list(
        db, page=page, page_size=page_size, **params
    )
    return Response.success(data=res)


@router.get("/stats", response_model=Response)
async def get_usage_stats(
    query: Annotated[UsageFilterQuery, Query()],
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """获取 AI 用量统计，仅管理员可访问"""
    res = await ai_usage_service.get_usage_stats(db, **query.model_dump())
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
