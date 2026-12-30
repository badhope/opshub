"""FastAPI 请求体模型（Pydantic v2）：由框架统一解析与校验，路由内不再手写字段检查。"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt


class LoginIn(BaseModel):
    username: str = ""
    password: str = ""
    code: str = ""
    remember: StrictBool = False


class ContainerActionIn(BaseModel):
    action: Literal["start", "stop", "restart"]


class UnitActionIn(BaseModel):
    unit: str
    scope: Literal["system", "user"] = "system"
    action: Literal["restart", "start", "stop"]


class QuickRunIn(BaseModel):
    index: StrictInt


class VaultIn(BaseModel):
    model_config = ConfigDict(extra="allow")
    category: str | None = None
    title: str | None = None
    username: str | None = None
    password: str | None = None
    url: str | None = None
    note: str | None = None
    sort: Any = None


class PasswordChangeIn(BaseModel):
    old: str = ""
    new: str = ""


class CodeIn(BaseModel):
    code: str = ""


class PasswordIn(BaseModel):
    password: str = ""

class ServerIdsIn(BaseModel):
    server_ids: list[str] = Field(min_length=1, max_length=100)


class BatchUnitItem(BaseModel):
    server_id: str
    unit: str
    scope: Literal["system", "user"] = "system"
    action: Literal["restart", "start", "stop"]


class BatchUnitsIn(BaseModel):
    items: list[BatchUnitItem] = Field(min_length=1, max_length=50)
    confirm: str = ""


class ContainerExecIn(BaseModel):
    cmd: str = Field(min_length=1, max_length=500)


class UserCreateIn(BaseModel):
    username: str = ""
    password: str = ""
    role: Literal["admin", "operator", "viewer"] = "viewer"


class UserUpdateIn(BaseModel):
    role: Literal["admin", "operator", "viewer"] | None = None
    active: StrictBool | None = None
    password: str | None = None


class TokenCreateIn(BaseModel):
    name: str = ""
    expires_days: StrictInt | None = None


class StackActionIn(BaseModel):
    action: Literal["restart", "start", "stop"]


class BatchContainerItem(BaseModel):
    server_id: str
    cid: str
    name: str = ""
    action: Literal["restart", "start", "stop"]


class BatchContainersIn(BaseModel):
    items: list[BatchContainerItem] = Field(min_length=1, max_length=100)
    confirm: str = ""


class NoteIn(BaseModel):
    note: str = ""


class SilenceIn(BaseModel):
    minutes: StrictInt = 60
    note: str = ""


class TemplatePreviewIn(BaseModel):
    title_template: str = ""
    body_template: str = ""
