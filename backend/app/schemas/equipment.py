from pydantic import BaseModel, ConfigDict, Field, field_validator


class EquipmentResponse(BaseModel):
    """实验室设备响应的字段。"""

    id: int
    lab_id: int
    lab_name: str | None = None
    name: str
    description: str | None = None
    img: str | None = None
    spec: str | None = None
    quantity: int
    status: int

    model_config = ConfigDict(from_attributes=True)


class EquipmentCreateRequest(BaseModel):
    """新增实验室设备的请求。"""

    lab_id: int = Field(gt=0, description="所属实验室 ID")
    name: str = Field(min_length=1, max_length=50, description="设备名称")
    description: str | None = Field(default=None, max_length=500)
    img: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=100)
    quantity: int = Field(default=1, ge=1, le=999)
    status: int = Field(default=1, ge=0, le=1)

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        """去除首尾空白。"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", "img", "spec", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，避免写入空串。"""
        if isinstance(value, str) and not value.strip():
            return None
        return value


class EquipmentUpdateRequest(BaseModel):
    """修改实验室设备的字段，均为可选，未提交的字段保持原值。"""

    lab_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=500)
    img: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=100)
    quantity: int | None = Field(default=None, ge=1, le=999)
    status: int | None = Field(default=None, ge=0, le=1)

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        """去除首尾空白。"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", "img", "spec", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，表示清空。"""
        if isinstance(value, str) and not value.strip():
            return None
        return value
