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
    scopes: list[str] | None = None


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


class ImagePullIn(BaseModel):
    ref: str = Field(min_length=1, max_length=255)


class ImageTagIn(BaseModel):
    ref: str = Field(min_length=1, max_length=255)
    target: str = Field(min_length=1, max_length=255)


class ImageRemoveIn(BaseModel):
    ref: str = Field(min_length=1, max_length=255)
    force: bool = False


class ImagePruneIn(BaseModel):
    all: bool = False
    confirm: str = ""


class VolumeCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    driver: str = "local"


class VolumeRemoveIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    confirm: str = ""


class ConfirmIn(BaseModel):
    confirm: str = ""


class NetworkCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    driver: str = "bridge"


class NetworkRemoveIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    confirm: str = ""


class ContainerLifecycleIn(BaseModel):
    action: Literal["pause", "unpause", "kill", "remove"]
    force: bool = False
    confirm: str = ""


class ContainerRenameIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ContainerUpdateIn(BaseModel):
    cpus: float | None = None
    memory_mb: StrictInt | None = None
    restart_policy: str = ""
    pids_limit: StrictInt | None = None


class ContainerCreateIn(BaseModel):
    image: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=80)
    ports: list[str] = Field(default_factory=list, max_length=32)
    env: dict[str, str] = Field(default_factory=dict)
    vault_env: dict[str, StrictInt] = Field(default_factory=dict)
    volumes: list[str] = Field(default_factory=list, max_length=32)
    network: str = ""
    restart: str = "unless-stopped"
    cpus: float | None = None
    memory_mb: StrictInt | None = None
    labels: dict[str, str] = Field(default_factory=dict)
    health_cmd: str = ""


class ComposeDeployIn(BaseModel):
    root: str = ""
    stack: str = Field(min_length=1, max_length=80)
    yaml: str = Field(default="", max_length=65536)
    env: str = Field(default="", max_length=32768)
    action: Literal["up", "down", "pull", "restart", "rollback"] = "up"
    var_scope: str = ""


class ComposeActionIn(BaseModel):
    root: str = ""
    stack: str = Field(min_length=1, max_length=80)
    action: Literal["up", "down", "pull", "restart", "rollback"]


class ComposeGitIn(BaseModel):
    root: str = ""
    stack: str = Field(min_length=1, max_length=80)
    repo_url: str = Field(min_length=1, max_length=400)
    branch: str = "main"
    subdir: str = ""
    vault_id: StrictInt | None = None


class RegistryLoginIn(BaseModel):
    registry: str = "docker.io"
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(default="", max_length=400)
    vault_id: StrictInt | None = None


class RegistryLogoutIn(BaseModel):
    registry: str = "docker.io"


class FirewallApplyIn(BaseModel):
    action: Literal["allow", "delete"] = "allow"
    port: str = Field(min_length=1, max_length=12)
    proto: Literal["tcp", "udp"] = "tcp"
    source: str = ""
    confirm: str = ""


class ConfirmWordIn(BaseModel):
    confirm: str = ""


class SmartTestIn(BaseModel):
    device: str = Field(min_length=1, max_length=40)
    confirm: str = ""


class SshKeyAddIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    public_key: str = Field(min_length=20, max_length=800)
    confirm: str = ""


class SshKeyRemoveIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    index: str = Field(min_length=1, max_length=8)
    confirm: str = ""


class PackageUpgradeIn(BaseModel):
    name: str = ""
    security_only: bool = False
    all: bool = False
    confirm: str = ""


class PanelFsPathIn(BaseModel):
    root: str = ""
    path: str = Field(min_length=1, max_length=400)


class PanelFsWriteIn(PanelFsPathIn):
    content: str = ""


class PanelFsRenameIn(PanelFsPathIn):
    new_name: str = Field(min_length=1, max_length=80)


class PanelFsDeleteIn(PanelFsPathIn):
    confirm: str = ""


class PanelFsChmodIn(PanelFsPathIn):
    mode: str = ""


class PanelFsArchiveIn(PanelFsPathIn):
    action: Literal["pack", "unpack"] = "pack"


class PanelSiteIn(BaseModel):
    root: str = ""
    name: str = Field(min_length=1, max_length=80)
    content: str = ""
    reload: bool = False


class PanelSiteDeleteIn(BaseModel):
    root: str = ""
    name: str = Field(min_length=1, max_length=80)
    confirm: str = ""


class SslUploadIn(BaseModel):
    root: str = ""
    name: str = Field(min_length=1, max_length=80)
    cert: str = ""
    key: str = ""


class SslIssueIn(BaseModel):
    domain: str = Field(min_length=1, max_length=200)
    email: str = ""
    webroot: str = "/var/www/certbot"
    dry_run: bool = True


class DbBackupIn(BaseModel):
    kind: Literal["mysql", "postgresql", "redis"] = "mysql"
    database: str = ""
    container: str = ""
    username: str = ""
    password: str = ""
    vault_id: StrictInt | None = None


class DbRestoreIn(DbBackupIn):
    filename: str = Field(min_length=1, max_length=160)
    confirm: str = ""


class DbPruneIn(BaseModel):
    days: StrictInt = 14


class RemoteUploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=160)
    target_id: str = Field(min_length=1, max_length=80)
