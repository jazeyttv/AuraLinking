from __future__ import annotations

from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import FBIConfig


def load_env(templates_dir: Path) -> Environment:
    return Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
        enable_async=False,
    )


def build_site(config: FBIConfig, workdir: Optional[Path] = None) -> Path:
    base = Path(workdir) if workdir else Path.cwd()
    templates_dir = base / "fbi_cli" / "templates"
    static_dir = base / "fbi_cli" / "themes"
    dist_dir = base / config.dist_dir
    dist_dir.mkdir(parents=True, exist_ok=True)

    env = load_env(templates_dir)
    template = env.get_template("index.html.j2")

    html = template.render(
        profile=config.profile,
        links=config.links,
        theme_name=config.theme.name,
    )

    (dist_dir / "index.html").write_text(html, encoding="utf-8")

    # Write theme CSS
    theme_css = (static_dir / f"{config.theme.name}.css").read_text(encoding="utf-8")
    (dist_dir / "theme.css").write_text(theme_css, encoding="utf-8")

    return dist_dir

