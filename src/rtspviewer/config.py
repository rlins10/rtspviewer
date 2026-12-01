"""Configuração persistente do rtspviewer.

Tudo fica no espaço do usuário (nunca exige root/administrador):

* Linux:   $XDG_CONFIG_HOME/rtspviewer  (padrão: ~/.config/rtspviewer)
* Windows: %APPDATA%\\rtspviewer
* macOS:   ~/Library/Application Support/rtspviewer

Este módulo não depende do Qt, para poder ser testado isoladamente.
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
CONFIG_VERSION = 1

VALID_LAYOUTS = (1, 2, 4, 8, 9, 10, 12)
DEFAULT_LAYOUT = 4
DEFAULT_RECONNECT_SECONDS = 5
MIN_RECONNECT_SECONDS = 1
MAX_RECONNECT_SECONDS = 300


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


@dataclass
class Config:
    layout: int = DEFAULT_LAYOUT
    reconnect_seconds: int = DEFAULT_RECONNECT_SECONDS
    cameras: list[Camera] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "Config":
        if not isinstance(data, dict):
            return cls()

        layout = data.get("layout", DEFAULT_LAYOUT)
        if layout not in VALID_LAYOUTS:
            layout = DEFAULT_LAYOUT

        try:
            reconnect = int(data.get("reconnect_seconds", DEFAULT_RECONNECT_SECONDS))
        except (TypeError, ValueError):
            reconnect = DEFAULT_RECONNECT_SECONDS
        reconnect = max(MIN_RECONNECT_SECONDS, min(MAX_RECONNECT_SECONDS, reconnect))

        raw_cameras = data.get("cameras", [])
        cameras: list[Camera] = []
        if isinstance(raw_cameras, list):
            for item in raw_cameras:
                cam = Camera.from_dict(item)
                if cam is not None:
                    cameras.append(cam)

        return cls(layout=layout, reconnect_seconds=reconnect, cameras=cameras)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": CONFIG_VERSION,
            "layout": self.layout,
            "reconnect_seconds": self.reconnect_seconds,
            "cameras": [c.to_dict() for c in self.cameras],
        }

    def active_cameras(self) -> list[Camera]:
        """Câmeras habilitadas e com URL, na ordem configurada."""
        return [c for c in self.cameras if c.enabled and c.url]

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
