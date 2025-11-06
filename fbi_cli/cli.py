from __future__ import annotations

import http.server
import os
import socketserver
import webbrowser
from pathlib import Path
from typing import Optional

import click
from colorama import Fore, Style

from .config import FBIConfig, LinkItem
from .site_builder import build_site


def _echo_info(text: str) -> None:
    click.echo(Fore.CYAN + text + Style.RESET_ALL)


def _echo_ok(text: str) -> None:
    click.echo(Fore.GREEN + text + Style.RESET_ALL)


def _echo_warn(text: str) -> None:
    click.echo(Fore.YELLOW + text + Style.RESET_ALL)


def _echo_err(text: str) -> None:
    click.echo(Fore.RED + text + Style.RESET_ALL)


@click.group(help="FBI.Cli - Build bio-link pages and manage uploads")
def cli() -> None:
    pass


@cli.command()
def init() -> None:
    """Create a new fbi.yml with defaults and folders."""
    cfg = FBIConfig.load()
    cfg.ensure_dirs()
    cfg.dump()
    _echo_ok("Initialized fbi.yml, uploads/, and dist/")


@cli.group()
def profile() -> None:
    """Profile settings."""
    pass


@profile.command("set")
@click.option("--username", type=str, help="Unique username, e.g., yourname")
@click.option("--name", "display_name", type=str, help="Display name")
@click.option("--bio", type=str, help="Short bio text")
@click.option("--avatar", type=str, help="Avatar URL or local path")
def profile_set(username: Optional[str], display_name: Optional[str], bio: Optional[str], avatar: Optional[str]) -> None:
    cfg = FBIConfig.load()
    if username is not None:
        cfg.profile.username = username
    if display_name is not None:
        cfg.profile.display_name = display_name
    if bio is not None:
        cfg.profile.bio = bio
    if avatar is not None:
        cfg.profile.avatar = avatar
    cfg.dump()
    _echo_ok("Profile updated.")


@cli.group()
def link() -> None:
    """Manage links."""
    pass


@link.command("add")
@click.argument("label")
@click.argument("url")
def link_add(label: str, url: str) -> None:
    cfg = FBIConfig.load()
    cfg.links.append(LinkItem(label=label, url=url))
    cfg.dump()
    _echo_ok(f"Added link: {label} -> {url}")


@link.command("list")
def link_list() -> None:
    cfg = FBIConfig.load()
    if not cfg.links:
        _echo_warn("No links yet.")
        return
    for i, link in enumerate(cfg.links):
        click.echo(f"{i+1}. {link.label} -> {link.url}")


@link.command("remove")
@click.argument("index", type=int)
def link_remove(index: int) -> None:
    cfg = FBIConfig.load()
    zero = index - 1
    if zero < 0 or zero >= len(cfg.links):
        _echo_err("Index out of range")
        raise SystemExit(1)
    removed = cfg.links.pop(zero)
    cfg.dump()
    _echo_ok(f"Removed: {removed.label}")


@link.command("reorder")
@click.argument("from_index", type=int)
@click.argument("to_index", type=int)
def link_reorder(from_index: int, to_index: int) -> None:
    cfg = FBIConfig.load()
    f = from_index - 1
    t = to_index - 1
    if f < 0 or f >= len(cfg.links) or t < 0 or t >= len(cfg.links):
        _echo_err("Index out of range")
        raise SystemExit(1)
    item = cfg.links.pop(f)
    cfg.links.insert(t, item)
    cfg.dump()
    _echo_ok("Reordered links.")


@cli.group()
def theme() -> None:
    """Theme settings."""
    pass


@theme.command("set")
@click.argument("name")
def theme_set(name: str) -> None:
    cfg = FBIConfig.load()
    cfg.theme.name = name
    cfg.dump()
    _echo_ok(f"Theme set to {name}")


@cli.command()
def build() -> None:
    """Build static site into dist/."""
    cfg = FBIConfig.load()
    cfg.ensure_dirs()
    dist = build_site(cfg)
    _echo_ok(f"Built site at {dist}")


@cli.command()
@click.option("--port", type=int, default=8080)
@click.option("--open", "open_browser", is_flag=True, default=False)
def serve(port: int, open_browser: bool) -> None:
    """Serve the built site from dist/."""
    cfg = FBIConfig.load()
    directory = Path(cfg.dist_dir)
    if not (directory / "index.html").exists():
        _echo_warn("No build found. Running build first...")
        build_site(cfg)

    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        _echo_info(f"Serving {directory} at http://127.0.0.1:{port}")
        os.chdir(directory)
        if open_browser:
            webbrowser.open_new_tab(f"http://127.0.0.1:{port}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            _echo_warn("Shutting down...")


@cli.group()
def upload() -> None:
    """Manage uploads (local or S3)."""
    pass


@upload.command("file")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def upload_file(path: str) -> None:
    cfg = FBIConfig.load()
    src = Path(path)
    if cfg.storage.mode == "local":
        dest_dir = Path(cfg.storage.local_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        dest.write_bytes(Path(src).read_bytes())
        _echo_ok(f"Copied to {dest}")
        return

    if cfg.storage.mode == "s3":
        try:
            import boto3  # type: ignore
        except Exception as e:
            _echo_err("boto3 is required for s3 mode. Install dependencies.")
            raise SystemExit(1)
        s3 = boto3.client("s3", region_name=cfg.storage.s3_region or None)
        key = f"{cfg.storage.s3_prefix}/{src.name}" if cfg.storage.s3_prefix else src.name
        s3.upload_file(str(src), cfg.storage.s3_bucket, key)
        _echo_ok(f"Uploaded to s3://{cfg.storage.s3_bucket}/{key}")
        return

    _echo_err("Unknown storage mode. Use 'local' or 's3'.")
    raise SystemExit(1)


def main() -> int:
    cli(standalone_mode=False)
    return 0


if __name__ == "__main__":
    main()

