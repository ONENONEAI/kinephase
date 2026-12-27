"""KinePhase consent page. The package is never a public static asset."""

import hashlib
import html
import io
import logging
import os
import re
import secrets
import threading
import time
import zipfile
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "public"
VERSION = "1.0.1"
TERMS = (ROOT / "KINEPHASE-TERMS.txt").read_bytes()
REV = hashlib.sha256(TERMS).hexdigest()
TTL = 900
LIMIT = 4096
STATIC = {
    "/site.css": ("text/css; charset=utf-8", (ASSETS / "site.css").read_bytes()),
    "/portal.js": ("text/javascript; charset=utf-8", (ASSETS / "portal.js").read_bytes()),
    "/umbrella.svg": ("image/svg+xml", (ASSETS / "umbrella.svg").read_bytes()),
    "/terms": ("text/plain; charset=utf-8", TERMS),
}
PAGE = (ASSETS / "index.html").read_text(encoding="utf-8")


def verified_package(package, sha256):
    if not package and not sha256:
        return None
    if not package or not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
        raise ValueError("Set both a private package path and its SHA-256.")
    path = Path(package).resolve()
    if ROOT in path.parents or not path.is_file() or path.stat().st_size > 32 * 1024**2:
        raise ValueError("Use a private ZIP outside the repository, up to 32 MiB.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("Package digest mismatch.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if (len(set(names)) != len(names)
                    or sum(f.file_size for f in z.infolist()) > 100 * 1024**2
                    or any(not n.startswith("kinephase/") or ".." in n.split("/")
                           or "\\" in n or ":" in n for n in names)):
                raise ValueError("Invalid package layout.")
            if z.read("kinephase/LICENSE") != TERMS:
                raise ValueError("The package and page must carry identical terms.")
            header = z.read("kinephase/SKILL.md").decode("utf-8-sig").splitlines()
            if not header or header[0] != "---" or "---" not in header[1:]:
                raise ValueError("Missing skill metadata.")
            metadata = header[1:header.index("---", 1)]
            if "name: kinephase" not in metadata:
                raise ValueError("Wrong package.")
            if f'  version: "{VERSION}"' not in metadata:
                raise ValueError("Wrong skill version.")
    except (KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        raise ValueError("Invalid skill ZIP.") from exc
    return data


def create_app(package=None, sha256=None):
    data = verified_package(package, sha256)
    pending = {}
    lock = threading.Lock()

    def app(env, start_response):
        path = env.get("PATH_INFO", "")
        method = env.get("REQUEST_METHOD", "")
        secure = "; Secure" if env.get("wsgi.url_scheme") == "https" else ""

        def respond(code, body, content_type="text/plain; charset=utf-8", extra=()):
            if isinstance(body, str):
                body = body.encode("utf-8")
            headers = [
                ("Content-Type", content_type),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "private, no-store"),
                ("Referrer-Policy", "no-referrer"),
                ("X-Content-Type-Options", "nosniff"),
                ("Content-Security-Policy", "default-src 'self'; base-uri 'none'; "
                 "object-src 'none'; frame-ancestors 'none'; form-action 'self'"),
            ]
            start_response(f"{code} {HTTPStatus(code).phrase}", headers + list(extra))
            return [body] if method != "HEAD" else []

        def cookie(value, age):
            return ("Set-Cookie", f"kp={value}; Max-Age={age}; Path=/; HttpOnly; SameSite=Strict{secure}")

        if path == "/" and method in ("GET", "HEAD"):
            extra, token = [], ""
            if data is not None and method == "GET":
                sid, token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
                with lock:
                    now = time.monotonic()
                    while pending:
                        first = next(iter(pending))
                        if pending[first][0] > now:
                            break
                        del pending[first]
                    if len(pending) >= LIMIT:
                        return respond(503, "请稍后再试。")
                    pending[sid] = (now + TTL, token)
                extra.append(cookie(sid, TTL))
            page = (PAGE.replace("{{STATE}}", "closed" if data is None else "ready")
                    .replace("{{VERSION}}", VERSION)
                    .replace("{{DISABLED}}", "disabled" if data is None else "")
                    .replace("{{TOKEN}}", token).replace("{{REV}}", REV)
                    .replace("{{TERMS}}", html.escape(TERMS.decode("utf-8"))))
            return respond(200, page, "text/html; charset=utf-8", extra)

        if path in STATIC and method in ("GET", "HEAD"):
            mime, content = STATIC[path]
            return respond(200, content, mime)

        if path != "/download":
            return respond(404, "没有此页面。")
        if method != "POST":
            return respond(405, "请从首页阅读协议。", extra=[("Allow", "POST")])
        if data is None:
            return respond(403, "下载暂未开放。")
        if env.get("HTTP_SEC_FETCH_SITE") not in (None, "same-origin"):
            return respond(403, "请从本站首页重新打开。")
        if env.get("CONTENT_TYPE", "").split(";")[0].strip() != "application/x-www-form-urlencoded":
            return respond(415, "请使用页面表单。")
        try:
            size = int(env.get("CONTENT_LENGTH", ""))
            if not 0 < size <= 2048:
                return respond(400, "请求无效。")
            form = parse_qs(env["wsgi.input"].read(size).decode("ascii"),
                            keep_blank_values=True, strict_parsing=True, max_num_fields=3)
            jar = SimpleCookie()
            jar.load(env.get("HTTP_COOKIE", ""))
            sid = jar["kp"].value
        except (ValueError, KeyError, CookieError):
            return respond(400, "请重新打开首页，并在阅读后选择是否同意。")
        if form.get("agree") != ["yes"] or form.get("terms") != [REV]:
            return respond(403, "请先核对当前版本的协议。")
        with lock:
            entry = pending.get(sid)
            if not entry or entry[0] <= time.monotonic() or form.get("token") != [entry[1]]:
                return respond(403, "页面已失效，请重新打开首页。")
            del pending[sid]
        logging.getLogger("kinephase").info("accepted terms=%s package=%s", REV, sha256)
        return respond(200, data, "application/zip", [
            ("Content-Disposition", f'attachment; filename="kinephase-{VERSION}.zip"'),
            cookie("", 0),
        ])

    return app


application = create_app(os.environ.get("KINEPHASE_PACKAGE"), os.environ.get("KINEPHASE_SHA256"))


if __name__ == "__main__":
    from wsgiref.simple_server import make_server

    with make_server("127.0.0.1", int(os.environ.get("PORT", "8792")), application) as server:
        print(f"Local preview: http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()
