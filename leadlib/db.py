"""SQLite 数据库层：建表、迁移、增删改查。"""
from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any, Sequence

from . import config, models

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
  id             TEXT PRIMARY KEY,
  company        TEXT NOT NULL,
  business       TEXT NOT NULL DEFAULT '',
  industry       TEXT NOT NULL DEFAULT '',
  region         TEXT NOT NULL DEFAULT '',
  website        TEXT NOT NULL DEFAULT '',
  phone          TEXT NOT NULL DEFAULT '',
  email          TEXT NOT NULL DEFAULT '',
  address        TEXT NOT NULL DEFAULT '',
  credibility    INTEGER NOT NULL DEFAULT 0,
  status         TEXT NOT NULL DEFAULT 'new',
  tags           TEXT NOT NULL DEFAULT '[]',
  follow_up_date TEXT NOT NULL DEFAULT '',
  notes          TEXT NOT NULL DEFAULT '',
  created_at     TEXT NOT NULL DEFAULT '',
  updated_at     TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS contacts (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id  TEXT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
  name     TEXT NOT NULL DEFAULT '',
  title    TEXT NOT NULL DEFAULT '',
  phone    TEXT NOT NULL DEFAULT '',
  email    TEXT NOT NULL DEFAULT '',
  wechat   TEXT NOT NULL DEFAULT '',
  linkedin TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sources (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id TEXT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
  name    TEXT NOT NULL DEFAULT '',
  url     TEXT NOT NULL DEFAULT '',
  trusted INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS search_history (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  timestamp TEXT NOT NULL DEFAULT '',
  query     TEXT NOT NULL DEFAULT '',
  results   INTEGER NOT NULL DEFAULT 0,
  new_leads INTEGER NOT NULL DEFAULT 0,
  industry  TEXT NOT NULL DEFAULT '',
  region    TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  salt          TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'user',
  created_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_leads_industry ON leads(industry);
CREATE INDEX IF NOT EXISTS idx_leads_region   ON leads(region);
CREATE INDEX IF NOT EXISTS idx_leads_status   ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_updated  ON leads(updated_at);
CREATE INDEX IF NOT EXISTS idx_contacts_lead  ON contacts(lead_id);
CREATE INDEX IF NOT EXISTS idx_sources_lead   ON sources(lead_id);
"""


def connect() -> sqlite3.Connection:
    path = config.db_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# 反序列化（Row -> dict）
# --------------------------------------------------------------------------- #
def _lead_from_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    try:
        d["tags"] = json.loads(d.get("tags") or "[]")
    except (TypeError, json.JSONDecodeError):
        d["tags"] = []
    return d


def _attach_children(conn: sqlite3.Connection, leads: list[dict]) -> None:
    if not leads:
        return
    ids = [l["id"] for l in leads]
    marks = ",".join("?" * len(ids))
    c_rows = conn.execute(
        f"SELECT * FROM contacts WHERE lead_id IN ({marks})", ids
    ).fetchall()
    s_rows = conn.execute(
        f"SELECT * FROM sources WHERE lead_id IN ({marks})", ids
    ).fetchall()
    cmap: dict[str, list[dict]] = {}
    smap: dict[str, list[dict]] = {}
    for c in c_rows:
        cmap.setdefault(c["lead_id"], []).append({
            k: c[k] for k in ("name", "title", "phone", "email", "wechat", "linkedin")
        })
    for s in s_rows:
        smap.setdefault(s["lead_id"], []).append({
            "name": s["name"], "url": s["url"], "trusted": bool(s["trusted"]),
        })
    for lead in leads:
        lead["contacts"] = cmap.get(lead["id"], [])
        lead["sources"] = smap.get(lead["id"], [])


# --------------------------------------------------------------------------- #
# 查询
# --------------------------------------------------------------------------- #
def fetch_leads(
    where: str = "",
    params: Sequence[Any] = (),
    limit: int | None = None,
    offset: int = 0,
    order: str = "updated_at DESC",
) -> list[dict]:
    sql = f"SELECT * FROM leads{where} ORDER BY {order}"
    if limit is not None:
        sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"
    conn = connect()
    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
        leads = [_lead_from_row(r) for r in rows]
        _attach_children(conn, leads)
        return leads
    finally:
        conn.close()


def count_leads(where: str = "", params: Sequence[Any] = ()) -> int:
    conn = connect()
    try:
        return conn.execute(f"SELECT COUNT(*) FROM leads{where}", tuple(params)).fetchone()[0]
    finally:
        conn.close()


def get_lead(lead_id: str) -> dict | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        if not row:
            return None
        lead = _lead_from_row(row)
        _attach_children(conn, [lead])
        return lead
    finally:
        conn.close()


def fetch_companies(where: str = "", params: Sequence[Any] = ()) -> list[dict]:
    """只取 id/company/region/status，供查重与已有公司清单用（不加载子表）。"""
    conn = connect()
    try:
        rows = conn.execute(
            f"SELECT id, company, region, status FROM leads{where}", tuple(params)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# 写入
# --------------------------------------------------------------------------- #
def _write_children(conn: sqlite3.Connection, lead: dict) -> None:
    for c in lead.get("contacts") or []:
        conn.execute(
            "INSERT INTO contacts (lead_id,name,title,phone,email,wechat,linkedin) VALUES (?,?,?,?,?,?,?)",
            (lead["id"], c.get("name", ""), c.get("title", ""), c.get("phone", ""),
             c.get("email", ""), c.get("wechat", ""), c.get("linkedin", "")),
        )
    for s in lead.get("sources") or []:
        conn.execute(
            "INSERT INTO sources (lead_id,name,url,trusted) VALUES (?,?,?,?)",
            (lead["id"], s.get("name", ""), s.get("url", ""), 1 if s.get("trusted", True) else 0),
        )


def _insert_lead_into(conn: sqlite3.Connection, lead: dict) -> None:
    conn.execute(
        """INSERT INTO leads (id,company,business,industry,region,website,phone,email,address,
                             credibility,status,tags,follow_up_date,notes,created_at,updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            lead["id"], lead.get("company", ""), lead.get("business", ""),
            lead.get("industry", ""), lead.get("region", ""), lead.get("website", ""),
            lead.get("phone", ""), lead.get("email", ""), lead.get("address", ""),
            int(lead.get("credibility", 0) or 0), lead.get("status", models.STATUS_NEW),
            json.dumps(lead.get("tags") or [], ensure_ascii=False),
            lead.get("follow_up_date", ""), lead.get("notes", ""),
            lead.get("created_at", models.now_str()), lead.get("updated_at", models.now_str()),
        ),
    )
    _write_children(conn, lead)


def insert_lead(lead: dict) -> None:
    conn = connect()
    try:
        _insert_lead_into(conn, lead)
        conn.commit()
    finally:
        conn.close()


def update_lead_full(lead: dict) -> None:
    """整条覆盖更新（含子表 contacts/sources）。"""
    conn = connect()
    try:
        conn.execute("DELETE FROM contacts WHERE lead_id = ?", (lead["id"],))
        conn.execute("DELETE FROM sources WHERE lead_id = ?", (lead["id"],))
        conn.execute(
            """UPDATE leads SET company=?, business=?, industry=?, region=?, website=?, phone=?,
                                 email=?, address=?, credibility=?, status=?, tags=?,
                                 follow_up_date=?, notes=?, updated_at=?
               WHERE id=?""",
            (
                lead.get("company", ""), lead.get("business", ""), lead.get("industry", ""),
                lead.get("region", ""), lead.get("website", ""), lead.get("phone", ""),
                lead.get("email", ""), lead.get("address", ""),
                int(lead.get("credibility", 0) or 0), lead.get("status", models.STATUS_NEW),
                json.dumps(lead.get("tags") or [], ensure_ascii=False),
                lead.get("follow_up_date", ""), lead.get("notes", ""),
                models.now_str(), lead["id"],
            ),
        )
        _write_children(conn, lead)
        conn.commit()
    finally:
        conn.close()


def delete_lead(lead_id: str) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def insert_search_history(query: str, results: int, new_leads: int, industry: str = "", region: str = "") -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO search_history (timestamp,query,results,new_leads,industry,region) VALUES (?,?,?,?,?,?)",
            (models.now_str(), query, int(results), int(new_leads), industry or "", region or ""),
        )
        conn.commit()
    finally:
        conn.close()


def fetch_search_history(limit: int = 100) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# 迁移：旧版 leads.json -> SQLite
# --------------------------------------------------------------------------- #
def migrate_from_json() -> int:
    """旧版 leads.json → SQLite（仅当库为空且旧文件存在时）。返回导入条数。"""
    legacy = config.leads_file()
    if not legacy.exists():
        return 0
    conn = connect()
    try:
        if conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] > 0:
            return 0
        try:
            data = json.loads(legacy.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return 0
        items = data.get("leads", []) if isinstance(data, dict) else []
        inserted = 0
        for item in items:
            if not isinstance(item, dict) or not item.get("company"):
                continue
            now = models.now_str()
            lead = {
                "id": item.get("id") or str(uuid.uuid4()),
                "company": item.get("company", ""),
                "business": item.get("business", ""),
                "industry": item.get("industry", ""),
                "region": item.get("region", ""),
                "website": item.get("website", ""),
                "phone": item.get("phone", ""),
                "email": item.get("email", ""),
                "address": item.get("address", ""),
                "credibility": int(item.get("credibility", 0) or 0),
                "status": item.get("status") if item.get("status") in models.STATUSES else models.STATUS_NEW,
                "tags": item.get("tags") or [],
                "follow_up_date": item.get("follow_up_date", ""),
                "notes": item.get("notes", ""),
                "contacts": item.get("contacts") or [],
                "sources": item.get("sources") or [],
                "created_at": item.get("created_at", now),
                "updated_at": item.get("updated_at", now),
            }
            _insert_lead_into(conn, lead)
            inserted += 1
        conn.commit()
        return inserted
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# 用户（登录 / 多用户）
# --------------------------------------------------------------------------- #
def insert_user(username: str, password_hash: str, salt: str, role: str = "user") -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO users (username,password_hash,salt,role,created_at) VALUES (?,?,?,?,?)",
            (username, password_hash, salt, role, models.now_str()),
        )
        conn.commit()
    finally:
        conn.close()


def get_user_by_username(username: str) -> dict | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_users() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT id, username, role, created_at FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_user(username: str) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM users WHERE username = ?", (username,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def update_user_password(username: str, password_hash: str, salt: str) -> None:
    conn = connect()
    try:
        conn.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE username = ?",
            (password_hash, salt, username),
        )
        conn.commit()
    finally:
        conn.close()


def count_users() -> int:
    conn = connect()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()
