from pydantic import BaseModel, ConfigDict, Field


class ReservationCreateRequest(BaseModel):
    """创建预约的请求"""

    lab_id: int
    equipment_id: int | None = None
    date: str
    start_time: str
    end_time: str
    remark: str | None = None


class ReservationResponse(BaseModel):
    """预约列表的响应字段"""

    id: int
    user_id: int
    user_name: str | None = None
    lab_id: int
    lab_name: str | None = None
    equipment_id: int | None = None
    equipment_name: str | None = None
    type: str | None = None
    date: str
    start_time: str
    end_time: str
    remark: str | None = None
    status: int

    model_config = ConfigDict(from_attributes=True)


class AuditReservationRequest(BaseModel):
    """管理员审核预约的请求"""

    status: int = Field(ge=1, le=2, description="审核结果：1-通过，2-拒绝")
