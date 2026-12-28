from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.utils.datetime_utils import normalize_time

LabTime = Annotated[str | None, BeforeValidator(normalize_time)]


def validate_opening_hours(open_time: str | None, close_time: str | None) -> None:
    if open_time and close_time and open_time >= close_time:
        raise ValueError("关闭时间必须晚于开放时间")


class LabResponse(BaseModel):
    """实验室响应的字段"""

    id: int
    name: str
    location: str | None = None
    capacity: int
    open_time: LabTime = None
    close_time: LabTime = None
    description: str | None = None
    img: str | None = None
    status: int

    model_config = ConfigDict(from_attributes=True)


class LabCreateRequest(BaseModel):
    """新增实验室的请求"""

    name: str = Field(min_length=1, max_length=50, description="实验室名称")
    location: str | None = Field(default=None, max_length=100)
    capacity: int = Field(default=0, ge=0, le=10000)
    open_time: LabTime = None
    close_time: LabTime = None
    description: str | None = Field(default=None, max_length=500)
    img: str | None = Field(default=None, max_length=200)
    status: int = Field(default=1, ge=0, le=1)

    @model_validator(mode="after")
    def _validate_hours(self):
        validate_opening_hours(self.open_time, self.close_time)
        return self

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        """去除首尾空白"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "location", "open_time", "close_time", "description", "img", mode="before"
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，避免写入空串"""
        if isinstance(value, str) and not value.strip():
            return None
        return value


class LabUpdateRequest(BaseModel):
    """修改实验室的字段，均为可选，未提交的字段保持原值"""

    name: str | None = Field(default=None, min_length=1, max_length=50)
    location: str | None = Field(default=None, max_length=100)
    capacity: int | None = Field(default=None, ge=0, le=10000)
    open_time: LabTime = None
    close_time: LabTime = None
    description: str | None = Field(default=None, max_length=500)
    img: str | None = Field(default=None, max_length=200)
    status: int | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def _validate_hours(self):
        validate_opening_hours(self.open_time, self.close_time)
        return self

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        """去除首尾空白"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "location", "open_time", "close_time", "description", "img", mode="before"
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，表示清空"""
        if isinstance(value, str) and not value.strip():
            return None
        return value
