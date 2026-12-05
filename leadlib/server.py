"""HTTP REST API + 静态网页服务（仅标准库）。

启动：``python leadradar.py serve`` 后打开 http://127.0.0.1:8000
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import config, search, service

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}


def _send_json(handler: BaseHTTPRequestHandler, obj, status: int = 200) -> None:
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(body)


def _send_bytes(
    handler: BaseHTTPRequestHandler,
    data: bytes,
    content_type: str,
    *,
    disposition: str | None = None,
    status: int = 200,
) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    if disposition:
        handler.send_header("Content-Disposition", disposition)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(data)


class Handler(BaseHTTPRequestHandler):
    server_version = "LeadRadar/0.4.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 静默访问日志
        return

    # ---- 工具 ----
    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def _qs(self) -> dict:
        return parse_qs(urlparse(self.path).query)

    @staticmethod
    def _one(qs: dict, key: str) -> str | None:
        v = qs.get(key, [""])[0]
        return v or None

    # ---- 鉴权 ----
    def _token(self) -> str | None:
        tok = self.headers.get("X-Auth-Token", "").strip()
        if not tok:
            auth = self.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                tok = auth[7:].strip()
        return tok or None

    def _user(self) -> dict | None:
        return service.check_token(self._token())

    def _guard(self) -> bool:
        """鉴权关卡：关闭鉴权或公开路径直接放行；否则校验 token，失败回 401。"""
        if not config.auth_enabled():
            return True
        path = urlparse(self.path).path
        if not path.startswith("/api/") or path in ("/api/health", "/api/login", "/api/logout"):
            return True
        if self._user() is None:
            _send_json(self, {"error": "未登录或登录已过期"}, 401)
            return False
        return True

    def _require_admin(self) -> bool:
        if not config.auth_enabled():
            return True
        user = self._user()
        if user and user.get("role") == "admin":
            return True
        _send_json(self, {"error": "需要管理员权限"}, 403)
        return False

    # ---- 密钥设置（演示版：由使用者填入自己的 API Key）----
    @staticmethod
    def _settings() -> dict:
        def mask(v: str) -> str:
            v = (v or "").strip()
            if not v:
                return ""
            return v[:4] + "****" + v[-4:] if len(v) > 8 else "****"

        tyc = os.environ.get("TYC_TOKEN", "")
        amap = os.environ.get("AMAP_API_KEY", "")
        serper = os.environ.get("SERPER_API_KEY", "")
        llm = config.llm_config()
        ai_key = (llm.get("key") or "").strip()
        return {
            "tyc_configured": bool(tyc.strip()),
            "tyc_masked": mask(tyc),
            "amap_configured": bool(amap.strip()),
            "amap_masked": mask(amap),
            "serper_configured": bool(serper.strip()),
            "ai_configured": bool(ai_key),
            "ai_masked": mask(ai_key),
            "ai_base": llm.get("base") or "",
            "ai_model": llm.get("model") or "",
            "demo": True,
        }

    # ---- HTTP 方法 ----
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Auth-Token")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        qs = self._qs()
        try:
            if not self._guard():
                return
            if path == "/api/health":
                return _send_json(self, {"status": "ok", "version": "0.4.0", "db": str(config.db_file()), "auth": config.auth_enabled()})
            if path == "/api/stats":
                return _send_json(self, service.stats())
            if path == "/api/me":
                if not config.auth_enabled():
                    return _send_json(self, {"username": "local", "role": "admin", "auth": False})
                u = self._user()
                if not u:
                    return _send_json(self, {"error": "未登录"}, 401)
                return _send_json(self, {"username": u["username"], "role": u["role"], "auth": True})
            if path == "/api/users":
                if not self._require_admin():
                    return
                return _send_json(self, {"users": service.list_users()})
            if path == "/api/sources":
                return _send_json(self, {"sources": search.sources_status()})
            if path == "/api/settings":
                return _send_json(self, self._settings())
            if path == "/api/reminders":
                return _send_json(self, service.reminders())
            if path == "/api/leads":
                return _send_json(self, self._list_leads(qs))
            m = re.fullmatch(r"/api/leads/([^/]+)", path)
            if m:
                lead = service.get_lead(unquote(m.group(1)))
                if lead is None:
                    return _send_json(self, {"error": "not found"}, 404)
                return _send_json(self, lead)
            if path == "/api/companies":
                return _send_json(self, {
                    "companies": service.existing_companies(self._one(qs, "industry"), self._one(qs, "region")),
                })
            if path == "/api/follow-ups":
                days = int(qs.get("days", ["7"])[0] or 7)
                return _send_json(self, {"items": service.follow_ups(days)})
            if path == "/api/search-history":
                return _send_json(self, {"items": service.search_history()})
            if path == "/api/export":
                return self._do_export(qs)
            return self._serve_static(path)
        except Exception as e:  # noqa: BLE001
            return _send_json(self, {"error": str(e)}, 500)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if not self._guard():
                return
            if path == "/api/login":
                data = self._body()
                result = service.authenticate(data.get("username", "").strip(), data.get("password", ""))
                if result is None:
                    return _send_json(self, {"error": "用户名或密码错误"}, 401)
                return _send_json(self, result)
            if path == "/api/logout":
                service.logout(self._token())
                return _send_json(self, {"ok": True})
            if path == "/api/outreach":
                data = self._body()
                lead_id = service.resolve_lead_id(data.get("id", "")) or data.get("id", "")
                pitch = service.generate_outreach(
                    lead_id, data.get("tone", "专业"),
                    data.get("channel", "email"), use_llm=not data.get("no_llm", False),
                )
                if pitch is None:
                    return _send_json(self, {"error": "not found"}, 404)
                return _send_json(self, pitch)
            if path == "/api/users":
                if not self._require_admin():
                    return
                data = self._body()
                try:
                    user = service.create_user(data.get("username", ""), data.get("password", ""), data.get("role", "user"))
                except ValueError as e:
                    return _send_json(self, {"error": str(e)}, 400)
                return _send_json(self, user, 201)
            if path == "/api/leads":
                data = self._body()
                try:
                    lead = service.create_lead(data)
                except service.LeadExistsError as e:
                    return _send_json(self, {"error": str(e)}, 409)
                except ValueError as e:
                    return _send_json(self, {"error": str(e)}, 400)
                return _send_json(self, lead, 201)
            if path == "/api/import":
                data = self._body()
                items = data.get("leads") or data.get("items") or []
                added, total = service.import_items(items)
                return _send_json(self, {"added": added, "total": total})
            if path == "/api/search":
                return _send_json(self, self._do_search(self._body()))
            if path == "/api/log-search":
                data = self._body()
                service.log_search(
                    data.get("query", ""), data.get("results", 0), data.get("new_leads", 0),
                    data.get("industry", ""), data.get("region", ""),
                )
                return _send_json(self, {"ok": True})
            if path == "/api/enrich":
                data = self._body()
                if data.get("id"):
                    lead_id = service.resolve_lead_id(data.get("id", "")) or data.get("id", "")
                    result = service.enrich_lead(lead_id)
                    if result is None:
                        return _send_json(self, {"error": "not found"}, 404)
                    return _send_json(self, result)
                try:
                    limit = int(data.get("limit", 20) or 20)
                except (TypeError, ValueError):
                    limit = 20
                return _send_json(self, service.enrich_many(limit))
            if path == "/api/settings":
                data = self._body()
                updates = {}
                if data.get("tyc_token"):
                    updates["TYC_TOKEN"] = data["tyc_token"]
                if data.get("amap_key"):
                    updates["AMAP_API_KEY"] = data["amap_key"]
                if data.get("serper_key"):
                    updates["SERPER_API_KEY"] = data["serper_key"]
                if data.get("ai_key"):
                    updates["LEADRADAR_LLM_KEY"] = data["ai_key"]
                if data.get("ai_base"):
                    updates["LEADRADAR_LLM_BASE"] = data["ai_base"]
                if data.get("ai_model"):
                    updates["LEADRADAR_LLM_MODEL"] = data["ai_model"]
                try:
                    config.save_env(updates)
                except OSError as e:
                    return _send_json(self, {"error": f"保存失败：{e}"}, 500)
                return _send_json(self, {"ok": True, "saved": list(updates)})
            if path == "/api/auto-mine":
                data = self._body()
                try:
                    result = service.auto_mine(
                        industry=str(data.get("industry", "")),
                        region=str(data.get("region", "")),
                        company_type=str(data.get("company_type", "")),
                        keywords=data.get("keywords") or [],
                        backend=str(data.get("backend") or "agent"),
                        backends=[str(b) for b in (data.get("backends") or [])],
                        group_name=str(data.get("group_name", "")),
                        use_ai=bool(data.get("use_ai", True)),
                        num=int(data.get("num", 10) or 10),
                    )
                except ValueError as e:
                    return _send_json(self, {"error": str(e)}, 400)
                return _send_json(self, result)
            if path == "/api/send":
                data = self._body()
                lead_id = service.resolve_lead_id(data.get("id", "")) or data.get("id", "")
                try:
                    result = service.send_pitch(
                        lead_id, to=data.get("to", ""),
                        tone=data.get("tone", "专业"), use_llm=not data.get("no_llm", False),
                    )
                except ValueError as e:
                    return _send_json(self, {"error": str(e)}, 400)
                except Exception as e:  # noqa: BLE001
                    return _send_json(self, {"error": str(e)}, 500)
                if result is None:
                    return _send_json(self, {"error": "not found"}, 404)
                return _send_json(self, result)
            return _send_json(self, {"error": "not found"}, 404)
        except Exception as e:  # noqa: BLE001
            return _send_json(self, {"error": str(e)}, 500)

    def do_PUT(self):
        if not self._guard():
            return
        m = re.fullmatch(r"/api/leads/([^/]+)", urlparse(self.path).path)
        if not m:
            return _send_json(self, {"error": "not found"}, 404)
        try:
            lead = service.update_lead(unquote(m.group(1)), self._body())
            if lead is None:
                return _send_json(self, {"error": "not found"}, 404)
            return _send_json(self, lead)
        except Exception as e:  # noqa: BLE001
            return _send_json(self, {"error": str(e)}, 500)

    def do_DELETE(self):
        if not self._guard():
            return
        path = urlparse(self.path).path
        mu = re.fullmatch(r"/api/users/([^/]+)", path)
        if mu:
            if not self._require_admin():
                return
            return _send_json(self, {"deleted": service.delete_user(unquote(mu.group(1)))})
        m = re.fullmatch(r"/api/leads/([^/]+)", path)
        if not m:
            return _send_json(self, {"error": "not found"}, 404)
        ok = service.delete_lead(unquote(m.group(1)))
        return _send_json(self, {"deleted": ok}, 200 if ok else 404)

    # ---- 业务 ----
    def _list_leads(self, qs) -> dict:
        one = self._one
        limit = int(qs.get("limit", ["50"])[0] or 50)
        offset = int(qs.get("offset", ["0"])[0] or 0)
        credibility = one(qs, "credibility")
        common = dict(
            industry=one(qs, "industry"), region=one(qs, "region"),
            status=one(qs, "status"), company=one(qs, "company"),
            tag=one(qs, "tag"), credibility=int(credibility) if credibility else None,
            keyword=one(qs, "keyword"),
        )
        leads = service.list_leads(**common, limit=limit, offset=offset)
        total = service.count_leads(**common)
        return {"total": total, "leads": leads}

    def _do_search(self, data) -> dict:
        backend = data.get("backend", "agent")
        keywords = data.get("keywords") or data.get("keyword")
        queries = search.build_queries(
            data.get("industry", ""), data.get("region", ""),
            data.get("company_type", ""), keywords,
        )
        existing = service.existing_companies(data.get("industry"), data.get("region"))
        if backend == "agent":
            return {"queries": queries, "existing": existing}
        try:
            results = search.run_search(backend, queries, int(data.get("num", 10)))
        except Exception as e:  # noqa: BLE001
            raise ValueError(str(e)) from e
        return {"queries": queries, "existing": existing, "results": results}

    def _do_export(self, qs):
        fmt = qs.get("format", ["csv"])[0]
        tmp = config.export_dir() / f"leads-{uuid.uuid4().hex[:8]}.{fmt if fmt == 'xlsx' else 'csv'}"
        try:
            out = service.export(fmt, output=tmp)
        except ValueError as e:
            return _send_json(self, {"error": str(e)}, 400)
        data = out.read_bytes()
        ext = out.suffix
        _send_bytes(self, data, CONTENT_TYPES.get(ext, "application/octet-stream"),
                    disposition=f'attachment; filename="leads{ext}"')
        try:
            out.unlink()
        except OSError:
            pass

    def _serve_static(self, path: str):
        if path in ("/", ""):
            path = "/index.html"
        web = config.web_dir().resolve()
        target = (web / path.lstrip("/")).resolve()
        if not (target == web or web in target.parents) or not target.is_file():
            return _send_json(self, {"error": "not found"}, 404)
        _send_bytes(self, target.read_bytes(), CONTENT_TYPES.get(target.suffix, "application/octet-stream"))


def _open_browser(url: str) -> None:
    """延迟打开默认浏览器（等服务器真正监听后再开，避免过早打开失败）。"""
    import threading
    import webbrowser

    threading.Timer(0.8, lambda: webbrowser.open(url)).start()


def _start_reminder_thread(interval_minutes: int) -> None:
    """后台线程：每隔 interval 分钟检查待跟进，有则弹桌面提醒。"""
    import threading

    from . import notify

    def loop():
        while True:
            msg = service.reminder_notification()
            if msg:
                notify.notify(msg[0], msg[1])
            time.sleep(interval_minutes * 60)

    threading.Thread(target=loop, daemon=True, name="leadradar-reminder").start()


def serve(host: str | None = None, port: int | None = None, *, open_browser: bool = True) -> None:
    migrated = service.init()
    host = host or config.server_host()
    port = port or config.server_port()
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}"
    print(f"📡 B2B 获客雷达已启动：{url}")
    print(f"   数据库：{config.db_file()}")
    if migrated:
        print(f"   已从旧版 JSON 迁移 {migrated} 条线索")
    if config.auth_enabled():
        print("   🔐 登录鉴权已开启")
        print(f"   默认账号 admin（初始密码：{config.admin_password() or 'admin123'}，可用 user reset 修改）")
    interval = config.remind_interval_minutes()
    if interval > 0:
        _start_reminder_thread(interval)
        print(f"   ⏰ 已开启定时提醒（每 {interval} 分钟检查一次待跟进）")
    if open_browser:
        _open_browser(url)
        print("   （已自动打开浏览器，如未弹出请手动访问上面的地址）")
    print("   按 Ctrl+C 停止服务")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 已停止")
    finally:
        httpd.server_close()
