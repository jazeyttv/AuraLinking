from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


DEFAULT_CONFIG_FILENAME = "fbi.yml"


@dataclass
class LinkItem:
    label: str
    url: str


@dataclass
class Profile:
    username: str = ""
    display_name: str = ""
    bio: str = ""
    avatar: str = ""  # path or URL


@dataclass
class StorageConfig:
    mode: str = "local"  # local | s3
    local_dir: str = "uploads"
    s3_bucket: str = ""
    s3_region: str = ""
    s3_prefix: str = ""


@dataclass
class Theme:
    name: str = "cyan"


@dataclass
class FBIConfig:
    profile: Profile = field(default_factory=Profile)
    links: List[LinkItem] = field(default_factory=list)
    theme: Theme = field(default_factory=Theme)
    storage: StorageConfig = field(default_factory=StorageConfig)
    dist_dir: str = "dist"

    @staticmethod
    def config_path(workdir: Optional[Path] = None) -> Path:
        base = Path(workdir) if workdir else Path.cwd()
        return base / DEFAULT_CONFIG_FILENAME

    @classmethod
    def load(cls, workdir: Optional[Path] = None) -> "FBIConfig":
        path = cls.config_path(workdir)
        if not path.exists():
            return FBIConfig()
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        profile = Profile(**(data.get("profile") or {}))
        theme = Theme(**(data.get("theme") or {}))
        storage = StorageConfig(**(data.get("storage") or {}))
        links_raw = data.get("links") or []
        links = [LinkItem(**item) for item in links_raw]
        dist_dir = data.get("dist_dir") or "dist"
        return FBIConfig(profile=profile, links=links, theme=theme, storage=storage, dist_dir=dist_dir)

    def dump(self, workdir: Optional[Path] = None) -> None:
        path = self.config_path(workdir)
        data: Dict[str, Any] = {
            "profile": {
                "username": self.profile.username,
                "display_name": self.profile.display_name,
                "bio": self.profile.bio,
                "avatar": self.profile.avatar,
            },
            "links": [
                {"label": link.label, "url": link.url} for link in self.links
            ],
            "theme": {"name": self.theme.name},
            "storage": {
                "mode": self.storage.mode,
                "local_dir": self.storage.local_dir,
                "s3_bucket": self.storage.s3_bucket,
                "s3_region": self.storage.s3_region,
                "s3_prefix": self.storage.s3_prefix,
            },
            "dist_dir": self.dist_dir,
        }
        path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def ensure_dirs(self, workdir: Optional[Path] = None) -> None:
        base = Path(workdir) if workdir else Path.cwd()
        (base / self.storage.local_dir).mkdir(parents=True, exist_ok=True)
        (base / self.dist_dir).mkdir(parents=True, exist_ok=True)

