from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

from flask import Flask, redirect, render_template_string, request, url_for, abort

from jinja2 import Environment, FileSystemLoader, select_autoescape

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "fbi_cli" / "templates"
THEMES_DIR = BASE_DIR / "fbi_cli" / "themes"


def get_db_path() -> Path:
    data_dir = Path(os.environ.get("FBI_DATA_DIR", BASE_DIR / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "fbi.sqlite3"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def migrate() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                username TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                bio TEXT DEFAULT '',
                avatar TEXT DEFAULT '',
                theme TEXT DEFAULT 'cyan'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                label TEXT NOT NULL,
                url TEXT NOT NULL,
                position INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(username) REFERENCES profiles(username)
            )
            """
        )
        conn.commit()


env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

INDEX_TEMPLATE = env.get_template("index.html.j2")

# Ensure database schema exists when the app is imported by gunicorn
migrate()

app = Flask(__name__)


@app.get("/")
def home():  # type: ignore[override]
    # Minimal landing with a form to create a page
    return render_template_string(
        """
        <!doctype html>
        <html>
        <head>
          <meta charset="utf-8" />
          <meta name="viewport" content="width=device-width, initial-scale=1" />
          <title>Create your FBI link</title>
          <link rel="stylesheet" href="/theme.css" />
          <style>main{max-width:720px;margin:40px auto;padding:24px;border:1px solid #223;border-radius:12px}</style>
        </head>
        <body>
          <main>
            <h1>Create your page</h1>
            <form method="post" action="{{ url_for('create') }}">
              <label>Username<br><input name="username" required placeholder="yourname" /></label><br><br>
              <label>Display name<br><input name="display_name" required placeholder="Your Name" /></label><br><br>
              <label>Bio<br><input name="bio" placeholder="Creator." /></label><br><br>
              <label>Avatar URL<br><input name="avatar" placeholder="https://..." /></label><br><br>
              <label>First link label<br><input name="link_label" placeholder="YouTube" /></label><br><br>
              <label>First link URL<br><input name="link_url" placeholder="https://youtube.com/..." /></label><br><br>
              <button type="submit">Create</button>
            </form>
          </main>
        </body>
        </html>
        """
    )


@app.post("/create")
def create():  # type: ignore[override]
    username = (request.form.get("username") or "").strip().lower()
    display_name = (request.form.get("display_name") or "").strip()
    bio = (request.form.get("bio") or "").strip()
    avatar = (request.form.get("avatar") or "").strip()
    link_label = (request.form.get("link_label") or "").strip()
    link_url = (request.form.get("link_url") or "").strip()

    if not username or not display_name:
        abort(400, "username and display_name are required")

    with get_conn() as conn:
        cur = conn.execute("SELECT 1 FROM profiles WHERE username=?", (username,))
        if cur.fetchone():
            abort(400, "Username already exists")
        conn.execute(
            "INSERT INTO profiles(username, display_name, bio, avatar, theme) VALUES (?, ?, ?, ?, 'cyan')",
            (username, display_name, bio, avatar),
        )
        if link_label and link_url:
            conn.execute(
                "INSERT INTO links(username, label, url, position) VALUES (?, ?, ?, 0)",
                (username, link_label, link_url),
            )
        conn.commit()

    return redirect(url_for("user_page", username=username))


@app.get("/u/<username>")
def user_page(username: str):  # type: ignore[override]
    username = (username or "").strip().lower()
    with get_conn() as conn:
        pcur = conn.execute(
            "SELECT username, display_name, bio, avatar, theme FROM profiles WHERE username=?",
            (username,),
        )
        row = pcur.fetchone()
        if not row:
            abort(404)
        lcur = conn.execute(
            "SELECT label, url FROM links WHERE username=? ORDER BY position ASC, id ASC",
            (username,),
        )
        links = [dict(label=r["label"], url=r["url"]) for r in lcur.fetchall()]

    # Render using the CLI template for consistent look
    html = INDEX_TEMPLATE.render(
        profile={
            "username": row["username"],
            "display_name": row["display_name"],
            "bio": row["bio"],
            "avatar": row["avatar"],
        },
        links=links,
        theme_name=row["theme"] or "cyan",
    )
    return html


@app.get("/theme.css")
def theme_css():  # type: ignore[override]
    # Always serve cyan for now
    css = (THEMES_DIR / "cyan.css").read_text(encoding="utf-8")
    return app.response_class(css, mimetype="text/css")


if __name__ == "__main__":
    migrate()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

