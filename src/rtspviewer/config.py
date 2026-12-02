"""Configuração persistente do rtspviewer.

Tudo fica no espaço do usuário (nunca exige root/administrador):

* Linux:   $XDG_CONFIG_HOME/rtspviewer  (padrão: ~/.config/rtspviewer)
* Windows: %APPDATA%\\rtspviewer
* macOS:   ~/Library/Application Support/rtspviewer

Este módulo não depende do Qt, para poder ser testado isoladamente.

Formato (versão 2): uma lista de grupos, cada um com nome, layout e câmeras.
Arquivos da versão 1 (lista única de câmeras) são migrados automaticamente
para um grupo chamado "Principal".
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

APP_NAME = "rtspviewer"
CONFIG_FILENAME = "config.json"
CONFIG_VERSION = 2

VALID_LAYOUTS = (1, 2, 4, 8, 9, 10, 12)
DEFAULT_LAYOUT = 4
DEFAULT_GROUP_NAME = "Principal"
DEFAULT_RECONNECT_SECONDS = 5
MIN_RECONNECT_SECONDS = 1
MAX_RECONNECT_SECONDS = 300
DEFAULT_ROTATE_SECONDS = 0  # 0 = rotação automática desligada
MAX_ROTATE_SECONDS = 3600


def config_dir() -> Path:
    """Pasta de configuração do usuário para a plataforma atual."""
    home = Path.home()
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg and os.path.isabs(xdg) else home / ".config"
    return base / APP_NAME


def config_path() -> Path:
    return config_dir() / CONFIG_FILENAME


def is_valid_rtsp_url(url: str) -> bool:
    """Valida de forma simples: esquema rtsp/rtsps e um host."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return False
    return parts.scheme.lower() in ("rtsp", "rtsps") and bool(parts.hostname)


def _valid_layout(value: Any) -> int:
    ok = isinstance(value, int) and not isinstance(value, bool) and value in VALID_LAYOUTS
    return value if ok else DEFAULT_LAYOUT


def _clamp_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


@dataclass
class Camera:
    name: str = ""
    url: str = ""
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: Any) -> "Camera | None":
        if not isinstance(data, dict):
            return None
        return cls(
            name=str(data.get("name", "")).strip(),
            url=str(data.get("url", "")).strip(),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "url": self.url, "enabled": self.enabled}


def _parse_cameras(raw: Any) -> list[Camera]:
    cameras: list[Camera] = []
    if isinstance(raw, list):
        for item in raw:
            cam = Camera.from_dict(item)
            if cam is not None:
                cameras.append(cam)
    return cameras


@dataclass
class Group:
    name: str = DEFAULT_GROUP_NAME
    layout: int = DEFAULT_LAYOUT
    cameras: list[Camera] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "Group | None":
        if not isinstance(data, dict):
            return None
        return cls(
            name=str(data.get("name", "")).strip(),
            layout=_valid_layout(data.get("layout", DEFAULT_LAYOUT)),
            cameras=_parse_cameras(data.get("cameras", [])),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "layout": self.layout,
            "cameras": [c.to_dict() for c in self.cameras],
        }

    def active_cameras(self) -> list[Camera]:
        """Câmeras habilitadas e com URL, na ordem configurada."""
        return [c for c in self.cameras if c.enabled and c.url]


@dataclass
class Config:
    groups: list[Group] = field(default_factory=lambda: [Group()])
    reconnect_seconds: int = DEFAULT_RECONNECT_SECONDS
    rotate_seconds: int = DEFAULT_ROTATE_SECONDS

    @classmethod
    def from_dict(cls, data: Any) -> "Config":
        if not isinstance(data, dict):
            return cls()

        reconnect = _clamp_int(
            data.get("reconnect_seconds"),
            DEFAULT_RECONNECT_SECONDS,
            MIN_RECONNECT_SECONDS,
            MAX_RECONNECT_SECONDS,
        )
        rotate = _clamp_int(
            data.get("rotate_seconds"), DEFAULT_ROTATE_SECONDS, 0, MAX_ROTATE_SECONDS
        )

        groups: list[Group] = []
        raw_groups = data.get("groups")
        if isinstance(raw_groups, list):
            for number, item in enumerate(raw_groups, start=1):
                group = Group.from_dict(item)
                if group is None:
                    continue
                if not group.name:
                    group.name = f"Grupo {number}"
                groups.append(group)
        elif "cameras" in data:
            # Versão 1: uma lista única de câmeras e um layout global.
            groups.append(
                Group(
                    name=DEFAULT_GROUP_NAME,
                    layout=_valid_layout(data.get("layout", DEFAULT_LAYOUT)),
                    cameras=_parse_cameras(data.get("cameras")),
                )
            )
        if not groups:
            groups.append(Group())

        return cls(groups=groups, reconnect_seconds=reconnect, rotate_seconds=rotate)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": CONFIG_VERSION,
            "reconnect_seconds": self.reconnect_seconds,
            "rotate_seconds": self.rotate_seconds,
            "groups": [g.to_dict() for g in self.groups],
        }

    def has_active_cameras(self) -> bool:
        return any(g.active_cameras() for g in self.groups)

    def copy(self) -> "Config":
        return Config.from_dict(self.to_dict())


def load_config(path: Path | None = None) -> Config:
    """Lê a configuração. Arquivo ausente ou corrompido devolve o padrão.

    Um arquivo corrompido é preservado como ``config.json.bak``.
    """
    path = path or config_path()
    if not path.exists():
        return Config()
    try:
        with path.open("r", encoding="utf-8") as fh:
            return Config.from_dict(json.load(fh))
    except (OSError, ValueError):
        try:
            os.replace(path, path.with_name(path.name + ".bak"))
        except OSError:
            pass
        return Config()


def save_config(config: Config, path: Path | None = None) -> Path:
    """Grava a configuração de forma atômica e com permissão restrita.

    As URLs RTSP podem conter usuário e senha, então o arquivo fica legível
    apenas pelo dono (0600 em sistemas POSIX).
    """
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(config.to_dict(), fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        try:
            os.chmod(tmp_name, 0o600)
        except OSError:
            pass
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return path
