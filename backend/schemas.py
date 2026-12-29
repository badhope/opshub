"""FastAPI 请求体模型（Pydantic v2）：由框架统一解析与校验，路由内不再手写字段检查。"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt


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