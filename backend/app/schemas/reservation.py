from datetime import date as Date
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ReservationAvailabilityRequest(BaseModel):
    """查询指定资源某天的占用情况，可选检查一个具体时段"""

    lab_id: int = Field(gt=0)
    equipment_id: int | None = Field(default=None, gt=0)
    date: str
    start_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")

    @field_validator("date", "start_time", "end_time", mode="before")
    @classmethod
    def _strip_time_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("date")
    @classmethod
    def _validate_date(cls, value: str) -> str:
        return Date.fromisoformat(value).isoformat()

    @model_validator(mode="after")
    def _validate_time_pair(self) -> "ReservationAvailabilityRequest":
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("开始时间和结束时间必须同时填写")
        return self


class ReservationCreateRequest(ReservationAvailabilityRequest):
    """创建预约的请求"""

    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    remark: str = Field(
        min_length=1,
        max_length=2000,
        description="预约备注（预约理由/用途），必填",
    )

    @field_validator("remark", mode="before")
    @classmethod
    def _strip_remark(cls, value: object) -> object:
        """去除首尾空白，空白内容视为未填写"""
        if isinstance(value, str):
            return value.strip()
        return value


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
    audit_reason: str | None = None
    audited_at: datetime | None = None
    create_time: datetime | None = None
    status: int

    model_config = ConfigDict(from_attributes=True)


class AuditReservationRequest(BaseModel):
    """管理员审核预约的请求"""

    status: int = Field(ge=1, le=2, description="审核结果：1-通过，2-拒绝")
    audit_reason: str | None = Field(
        default=None, max_length=2000, description="审核理由（选填，预约人可见）"
    )

    @field_validator("audit_reason", mode="before")
    @classmethod
    def _strip_reason(cls, value: object) -> object:
        return value.strip() or None if isinstance(value, str) else value


class ReservationTimeSlot(BaseModel):
    start_time: str
    end_time: str


class ReservationBusySlot(ReservationTimeSlot):
    status: int


class ReservationAvailabilityResponse(BaseModel):
    lab_id: int
    lab_name: str
    equipment_id: int | None = None
    equipment_name: str | None = None
    date: str
    open_time: str
    close_time: str
    start_time: str | None = None
    end_time: str | None = None
    is_available: bool | None = None
    reason: str | None = None
    busy_slots: list[ReservationBusySlot]
    available_slots: list[ReservationTimeSlot]
    conflicts: list[ReservationBusySlot]
