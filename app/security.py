"""Password hashing, signed sessions, login and CSRF protection."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from app.db import get_connection, init_db


def hash_password(password: str) -> str:
    if not 12 <= len(password) <= 256:
        raise ValueError("Use a password of 12 to 256 characters.")
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f"scrypt${salt}${digest}"


def check_password(password: str, encoded: str) -> bool:
    try:
        kind, salt, expected = encoded.split("$")
        if kind != "scrypt" or len(password) > 256:
            return False
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def owner(request: Request) -> str:
    return request.session.get("user", "local")


def csrf(request: Request) -> str:
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def configure_security(app, cfg, templates):
    db_path = cfg.resolve_path(cfg.database.path)
    conn = get_connection(db_path)
    init_db(conn)
    conn.close()
    secret_path = Path(db_path).parent / ".session-secret"
    try:
        with secret_path.open("x", encoding="ascii") as file:
            file.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    templates.env.globals["csrf"] = csrf
    attempts = {}

    @app.middleware("http")
    async def access_control(request: Request, call_next):
        public = request.url.path in {"/login", "/health"}
        if cfg.auth.enabled and not public and not request.session.get("user"):
            return RedirectResponse("/login", status_code=303)
        if cfg.auth.enabled and request.method == "POST":
            # Cache the body so downstream multipart/form endpoints can still consume it.
            if int(request.headers.get("content-length", "0") or 0) > 20 * 1024 * 1024:
                return HTMLResponse("Upload must be 20 MB or smaller.", status_code=413)
            body = await request.body()
            if len(body) > 20 * 1024 * 1024:
                return HTMLResponse("Upload must be 20 MB or smaller.", status_code=413)
            form = await request.form()
            supplied = str(form.get("csrf_token", ""))
            if not supplied or not hmac.compare_digest(supplied, csrf(request)):
                return HTMLResponse("Request expired. Reload the page and try again.", status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    # Added last so signed sessions wrap the access-control middleware.
    app.add_middleware(SessionMiddleware, secret_key=secret_path.read_text().strip(),
        https_only=cfg.auth.secure_cookie, same_site="strict", max_age=8 * 3600)

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request):
        return templates.TemplateResponse(request=request, name="login.html", context={"error": None})

    @app.post("/login", response_class=HTMLResponse)
    async def login(request: Request):
        form = await request.form()
        username, password = str(form.get("username", "")).strip(), str(form.get("password", ""))
        key = request.client.host if request.client else "local"
        now = time.monotonic()
        recent = [stamp for stamp in attempts.get(key, []) if now - stamp < 300]
        if len(recent) >= 10:
            return templates.TemplateResponse(request=request, name="login.html",
                context={"error": "Too many attempts. Try again in five minutes."}, status_code=429)
        conn = get_connection(db_path)
        try:
            row = conn.execute("SELECT password_hash FROM users WHERE username=?", (username,)).fetchone()
        finally:
            conn.close()
        if not row or not check_password(password, row["password_hash"]):
            attempts[key] = recent + [now]
            return templates.TemplateResponse(request=request, name="login.html",
                context={"error": "The username or password is incorrect."}, status_code=401)
        attempts.pop(key, None)
        request.session.clear()
        request.session.update(user=username, csrf=secrets.token_urlsafe(32))
        return RedirectResponse("/", status_code=303)

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login", status_code=303)
