import asyncio
import json
import logging
from collections.abc import Callable
from typing import Annotated

from langchain_core.tools import tool
from pydantic import Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.common.exceptions import BusinessException
from app.database import AsyncSessionLocal
from app.schemas.reservation import (
    ReservationAvailabilityRequest,
    ReservationCreateRequest,
)
from app.services import equipment_service, lab_service, reservation_service
from app.services.agent import kb_service
from app.utils.datetime_utils import business_now

logger = logging.getLogger(__name__)

# 单个实验室最多返回给模型的设备数，避免上下文过长
MAX_EQUIPMENT_COUNT = 100


def _error(message: str) -> str:
    """工具出错时返回 JSON，避免异常直接打断整次对话"""
    return json.dumps({"ok": False, "error": message}, ensure_ascii=False)


def build_tools(
    session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    kb_observer: Callable[[str, kb_service.SearchResult], None] | None = None,
) -> list:
    """各工具查询使用独立短会话，模型等待期间不持有数据库连接。"""

    @tool
    async def search_lab_docs(
        query: Annotated[
            str,
            Field(
                description="检索关键词或自然语言问题，例如预约规则、开放时间、取消规则、安全规范"
            ),
        ],
    ) -> str:
        """检索实验室知识库，查询预约规则、开放时间、安全规范、设备使用等说明资料"""
        try:
            # 向量编码和 Chroma 检索是同步阻塞操作，放到线程里避免卡住事件循环
            result = await asyncio.to_thread(kb_service.search_with_sources, query)
            if kb_observer is not None:
                kb_observer(query, result)
            return result.content or "没有检索到相关的资料"
        except Exception:
            logger.exception("检索实验室知识库失败")
            return _error("检索实验室知识库失败")

    @tool
    async def list_open_labs(
        keywords: Annotated[
            str, Field(description="实验室名称或位置关键字，可为空字符串")
        ] = "",
    ) -> str:
        """查询当前开放中的实验室列表"""
        try:
            keyword = keywords.strip() or None
            async with session_factory() as db:
                page = await lab_service.get_lab_page_list(
                    db, page=1, page_size=20, key_words=keyword, status=1
                )
            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "location": item.location,
                    "capacity": item.capacity,
                    "open_time": item.open_time,
                    "close_time": item.close_time,
                }
                for item in page.list
            ]
            return json.dumps({"total": page.total, "labs": rows}, ensure_ascii=False)
        except Exception:
            logger.exception("查询开放实验室失败")
            return _error("查询开放实验室失败")

    @tool
    async def list_lab_equipments(
        lab_id: Annotated[
            int, Field(description="实验室 ID，来自 list_open_labs 的返回")
        ],
        keywords: Annotated[
            str, Field(description="设备名称关键字，可为空字符串")
        ] = "",
    ) -> str:
        """查询设备状态（0维修、1正常）；不代表时段空闲，需另查预约占用"""
        try:
            keyword = keywords.strip() or None
            async with session_factory() as db:
                page = await equipment_service.get_equipment_page_list(
                    db,
                    page=1,
                    page_size=MAX_EQUIPMENT_COUNT,
                    key_words=keyword,
                    lab_id=int(lab_id),
                )
            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "lab_id": item.lab_id,
                    "lab_name": item.lab_name,
                    "spec": item.spec,
                    "quantity": item.quantity,
                    "status": item.status,
                }
                for item in page.list
            ]
            return json.dumps(
                {"total": page.total, "equipments": rows}, ensure_ascii=False
            )
        except Exception:
            logger.exception("查询实验室设备失败")
            return _error("查询实验室设备失败")

    @tool
    async def check_reservation_availability(
        lab_id: Annotated[int, Field(description="实验室 ID")],
        date: Annotated[str, Field(description="预约日期 YYYY-MM-DD")],
        equipment_id: Annotated[
            int | None, Field(description="设备 ID；只预约实验室时留空")
        ] = None,
        start_time: Annotated[
            str | None, Field(description="开始时间 HH:MM，与结束时间同时提供")
        ] = None,
        end_time: Annotated[
            str | None, Field(description="结束时间 HH:MM，与开始时间同时提供")
        ] = None,
    ) -> str:
        """查询所有用户的已占用和空闲时段。推荐时段或询问备注前必须查询，无需备注"""
        try:
            payload = ReservationAvailabilityRequest(
                lab_id=lab_id,
                equipment_id=equipment_id,
                date=date,
                start_time=start_time,
                end_time=end_time,
            )
            async with session_factory() as db:
                result = await reservation_service.get_reservation_availability(
                    db, payload
                )
            return json.dumps({"ok": True, **result.model_dump()}, ensure_ascii=False)
        except BusinessException as exc:
            return _error(exc.message)
        except ValidationError:
            return _error("请提供正确的日期 YYYY-MM-DD 和时段 HH:MM")
        except Exception:
            logger.exception("查询预约时段失败")
            return _error("查询预约时段失败，请稍后重试")

    @tool
    async def create_reservation_form(
        lab_id: Annotated[int, Field(description="实验室 ID")],
        date: Annotated[str, Field(description="预约日期，格式 YYYY-MM-DD")],
        start_time: Annotated[str, Field(description="开始时间，格式 HH:MM")],
        end_time: Annotated[str, Field(description="结束时间，格式 HH:MM")],
        remark: Annotated[
            str,
            Field(
                description=(
                    "预约理由/用途（备注），必填。"
                    "必须是用户明确说明的理由"
                )
            ),
        ],
        equipment_id: Annotated[
            int | None, Field(description="设备 ID；只预约实验室时留空")
        ] = None,
    ) -> str:
        """生成预约确认卡片展示给用户确认或编辑，不会直接提交预约"""
        try:
            remark_text = (remark or "").strip()
            if not remark_text:
                return _error(
                    "缺少预约备注（预约理由），请先询问用户预约理由后再生成预约卡片"
                )
            payload = ReservationCreateRequest(
                lab_id=int(lab_id),
                equipment_id=int(equipment_id) if equipment_id is not None else None,
                date=date.strip(),
                start_time=start_time.strip(),
                end_time=end_time.strip(),
                remark=remark_text,
            )
            async with session_factory() as db:
                lab, equipment = await reservation_service.validate_reservation(
                    db, payload
                )
            return json.dumps(
                {
                    "ok": True,
                    "message": (
                        "预约确认卡片已展示给用户，"
                        "请等待用户点击确认或编辑，不要声称预约已提交"
                    ),
                    "form": {
                        "lab_id": lab.id,
                        "lab_name": lab.name,
                        "equipment_id": equipment.id if equipment else None,
                        "equipment_name": equipment.name if equipment else None,
                        "date": payload.date,
                        "start_time": payload.start_time,
                        "end_time": payload.end_time,
                        "remark": payload.remark,
                    },
                },
                ensure_ascii=False,
            )
        except BusinessException as exc:
            return _error(exc.message)
        except ValidationError:
            return _error("预约信息格式错误，请检查日期、时段和备注（最多 2000 字）")
        except Exception:
            logger.exception("生成预约确认卡片失败")
            return _error("生成预约确认卡片失败，请稍后重试")

    @tool
    async def get_today() -> str:
        """获取服务器当前日期，用于把今天、明天、后天换算成具体日期，返回 YYYY-MM-DD"""
        return business_now().strftime("%Y-%m-%d")

    return [
        search_lab_docs,
        list_open_labs,
        list_lab_equipments,
        check_reservation_availability,
        create_reservation_form,
        get_today,
    ]
