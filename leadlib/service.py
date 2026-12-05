"""业务服务层：CLI 与 HTTP API 共用的核心逻辑。"""
from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import ai, config, db, enrich, mailer, models, notify, outreach, report


class LeadExistsError(ValueError):
    """公司已存在（发现相似记录）。"""


def init() -> int:
    """初始化数据库并迁移旧数据，返回迁移条数。"""
    db.init_db()
    migrated = db.migrate_from_json()
    ensure_admin()
    return migrated


def new_lead(company: str, **fields: Any) -> dict:
    """构造一条新线索，默认字段齐全，再覆盖传入字段。"""
    now = models.now_str()
    lead: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "company": company,
        "business": "", "industry": "", "region": "", "website": "",
        "phone": "", "email": "", "address": "",
        "contacts": [], "sources": [], "credibility": 0,
        "status": models.STATUS_NEW, "tags": [], "follow_up_date": "",
        "notes": "", "created_at": now, "updated_at": now,
    }
    for key, value in fields.items():
        if value not in (None, ""):
            lead[key] = value
    return lead


def _coerce_credibility(value: Any, sources: list | None = None) -> int:
    """把可信度收敛到 0-3；无法解析时按来源数量推断。"""
    try:
        return max(0, min(int(value), models.MAX_CREDIBILITY))
    except (TypeError, ValueError):
        return min(len(sources or []), models.MAX_CREDIBILITY)


# --------------------------------------------------------------------------- #
# 查重
# --------------------------------------------------------------------------- #
def find_duplicates(company: str) -> list[dict]:
    rows = db.fetch_companies()
    return models.find_duplicate_leads(rows, company)


def resolve_lead_id(prefix: str) -> str | None:
    """按 ID 前缀找到完整 ID（找不到返回 None）。"""
    for r in db.fetch_companies():
        if r.get("id", "").startswith(prefix):
            return r["id"]
    return None


# --------------------------------------------------------------------------- #
# CRUD
# --------------------------------------------------------------------------- #
def create_lead(data: dict) -> dict:
    company = (data.get("company") or "").strip()
    if not company:
        raise ValueError("公司名称不能为空")
    dups = find_duplicates(company)
    if dups:
        raise LeadExistsError(f"公司 \"{company}\" 可能已存在（{len(dups)} 条相似记录）")
    lead = new_lead(
        company,
        business=data.get("business", ""),
        industry=data.get("industry", ""),
        region=data.get("region", ""),
        website=data.get("website", ""),
        phone=data.get("phone", ""),
        email=data.get("email", ""),
        address=data.get("address", ""),
        notes=data.get("notes", ""),
        follow_up_date=data.get("follow_up_date", ""),
        contacts=data.get("contacts") or [],
        sources=data.get("sources") or [],
        tags=data.get("tags") or [],
    )
    if data.get("credibility") is not None:
        lead["credibility"] = _coerce_credibility(data["credibility"], lead["sources"])
    elif lead["sources"]:
        lead["credibility"] = min(len(lead["sources"]), models.MAX_CREDIBILITY)
    if data.get("status") in models.STATUSES:
        lead["status"] = data["status"]
    db.insert_lead(lead)
    return db.get_lead(lead["id"])


def get_lead(lead_id: str) -> dict | None:
    return db.get_lead(lead_id)


def _build_where(
    industry: str | None = None,
    region: str | None = None,
    status: str | None = None,
    company: str | None = None,
    tag: str | None = None,
    credibility: int | None = None,
    keyword: str | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if industry:
        clauses.append("industry LIKE ?")
        params.append(f"%{industry}%")
    if region:
        clauses.append("region LIKE ?")
        params.append(f"%{region}%")
    if status:
        clauses.append("status = ?")
        params.append(status)
    if company:
        clauses.append("company LIKE ?")
        params.append(f"%{company}%")
    if tag:
        clauses.append("EXISTS (SELECT 1 FROM json_each(leads.tags) WHERE json_each.value = ?)")
        params.append(tag)
    if credibility is not None:
        clauses.append("credibility >= ?")
        params.append(int(credibility))
    if keyword:
        kw = f"%{keyword}%"
        clauses.append("(company LIKE ? OR business LIKE ? OR industry LIKE ? OR region LIKE ?"
                       " OR phone LIKE ? OR email LIKE ? OR address LIKE ? OR notes LIKE ? OR tags LIKE ?)")
        params.extend([kw] * 9)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def list_leads(
    industry: str | None = None,
    region: str | None = None,
    status: str | None = None,
    company: str | None = None,
    tag: str | None = None,
    credibility: int | None = None,
    keyword: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    where, params = _build_where(industry, region, status, company, tag, credibility, keyword)
    return db.fetch_leads(where, params, limit=limit, offset=offset)


def count_leads(
    industry: str | None = None,
    region: str | None = None,
    status: str | None = None,
    company: str | None = None,
    tag: str | None = None,
    credibility: int | None = None,
    keyword: str | None = None,
) -> int:
    where, params = _build_where(industry, region, status, company, tag, credibility, keyword)
    return db.count_leads(where, params)


def update_lead(lead_id: str, changes: dict) -> dict | None:
    lead = db.get_lead(lead_id)
    if lead is None:
        return None
    for k in ("company", "business", "industry", "region", "website",
              "phone", "email", "address", "notes", "follow_up_date"):
        if k in changes and changes[k] is not None:
            lead[k] = changes[k]
    if changes.get("status") in models.STATUSES:
        lead["status"] = changes["status"]
    if "credibility" in changes and changes["credibility"] is not None:
        lead["credibility"] = _coerce_credibility(changes["credibility"], lead.get("sources"))
    if changes.get("tags") is not None:
        lead["tags"] = changes["tags"]
    if changes.get("contacts") is not None:
        lead["contacts"] = changes["contacts"]
    if changes.get("sources") is not None:
        lead["sources"] = changes["sources"]
        lead["credibility"] = min(len(lead["sources"]), models.MAX_CREDIBILITY)
    db.update_lead_full(lead)
    return db.get_lead(lead_id)


def delete_lead(lead_id: str) -> bool:
    return db.delete_lead(lead_id)


# --------------------------------------------------------------------------- #
# 统计 / 导出 / 搜索历史 / 跟进
# --------------------------------------------------------------------------- #
def _recent_7d(leads: list[dict]) -> dict:
    today = datetime.now(models.TZ).date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    counts = {d: 0 for d in days}
    for lead in leads:
        ca = (lead.get("created_at") or "")[:10]
        if ca in counts:
            counts[ca] += 1
    return {"labels": days, "values": [counts[d] for d in days]}


def stats() -> dict:
    leads = db.fetch_leads(order="id ASC")
    s = report.build_stats(leads)
    return {
        "total": s["total"],
        "status": dict(s["status"]),
        "industry": dict(s["industry"]),
        "region": dict(s["region"]),
        "credibility": {str(k): v for k, v in s["credibility"].items()},
        "has_phone": s["has_phone"],
        "has_email": s["has_email"],
        "has_contact": s["has_contact"],
        "has_follow_up": s["has_follow_up"],
        "recent_7d": _recent_7d(leads),
    }


def export(fmt: str = "csv", output: Path | None = None) -> Path:
    leads = db.fetch_leads(order="id ASC")
    if not leads:
        raise ValueError("暂无线索可导出")
    out = Path(output) if output else report.default_export_path(fmt)
    if fmt == "xlsx":
        try:
            return report.export_xlsx(leads, out)
        except ImportError:
            out = out.with_suffix(".csv")
            return report.export_csv(leads, out)
    return report.export_csv(leads, out)


def log_search(query: str, results: int = 0, new_leads: int = 0, industry: str = "", region: str = "") -> None:
    db.insert_search_history(query, results, new_leads, industry, region)


def search_history(limit: int = 100) -> list[dict]:
    return db.fetch_search_history(limit)


def existing_companies(industry: str | None = None, region: str | None = None) -> list[str]:
    where, params = _build_where(industry=industry, region=region)
    rows = db.fetch_companies(where, params)
    return [r["company"] for r in rows if r.get("company")]


def follow_ups(days: int = 7) -> list[dict]:
    today = date.today()
    horizon = today + timedelta(days=days)
    leads = db.fetch_leads(order="follow_up_date ASC")
    out: list[dict] = []
    for lead in leads:
        fd = lead.get("follow_up_date")
        if not fd:
            continue
        try:
            d = datetime.strptime(fd, "%Y-%m-%d").date()
        except ValueError:
            continue
        if d <= horizon:
            out.append({"lead": lead, "date": fd, "overdue": d < today})
    return out


def import_items(items: list[dict]) -> tuple[int, int]:
    """批量导入，跳过重复，返回 (新增数, 总数)。"""
    added = 0
    existing = db.fetch_companies()
    for item in items:
        if not isinstance(item, dict) or not item.get("company"):
            continue
        company = str(item.get("company", "")).strip()
        if not company:
            continue
        if models.find_duplicate_leads(existing, company):
            continue
        lead = new_lead(
            company,
            business=item.get("business", ""),
            industry=item.get("industry", ""),
            region=item.get("region", ""),
            website=item.get("website", ""),
            phone=item.get("phone", ""),
            email=item.get("email", ""),
            address=item.get("address", ""),
            notes=item.get("notes", ""),
            follow_up_date=item.get("follow_up_date", ""),
            contacts=item.get("contacts") or [],
            sources=item.get("sources") or [],
            tags=item.get("tags") or [],
        )
        lead["credibility"] = _coerce_credibility(item.get("credibility"), lead["sources"])
        if item.get("status") in models.STATUSES:
            lead["status"] = item["status"]
        db.insert_lead(lead)
        existing.append({"id": lead["id"], "company": company})
        added += 1
    return added, db.count_leads()


# --------------------------------------------------------------------------- #
# 一键获客：搜索 → AI 筛选 → 存入线索库（自动分组）
# --------------------------------------------------------------------------- #
def result_to_lead(r: dict, industry: str = "", region: str = "") -> dict:
    """把一条搜索结果映射成线索字段（与前端 resultToLead 保持一致）。"""
    company = (r.get("company") or r.get("title") or r.get("name") or "").strip()
    url = str(r.get("url") or "")
    return {
        "company": company,
        "phone": str(r.get("phone") or ""),
        "email": str(r.get("email") or ""),
        "address": str(r.get("address") or ""),
        "website": url if url.startswith(("http://", "https://")) else "",
        "industry": industry or "",
        "region": r.get("city") or r.get("district") or region or "",
        "business": str(
            r.get("business_scope") or r.get("category") or r.get("status") or r.get("snippet") or ""
        )[:500],
        "notes": f"来自「{r.get('backend', '')}」搜索",
    }


_BACKEND_PREFERENCE = ["tyc", "amap", "cnbiz", "qcc", "serper", "bing", "linkedin"]


def _first_configured_backend() -> str | None:
    """按偏好顺序挑一个已配置密钥的联网搜索后端。"""
    from . import search

    configured = {s["name"] for s in search.sources_status() if s.get("configured")}
    for name in _BACKEND_PREFERENCE:
        if name in configured:
            return name
    return None


def screen_items(
    items: list[dict], industry: str = "", region: str = "", company_type: str = ""
) -> tuple[list[int], str]:
    """让 AI 筛选候选公司，返回 (保留的索引列表, 说明)。失败则全保留。"""
    if not items:
        return [], "没有搜索结果"
    if not ai.configured():
        return list(range(len(items))), "未配置 AI，已保留全部结果"
    brief = [
        {
            "i": i,
            "name": it.get("company") or it.get("title") or it.get("name") or "",
            "addr": it.get("address", ""),
            "phone": it.get("phone", ""),
            "brief": str(it.get("snippet") or it.get("business_scope") or it.get("category") or "")[:120],
        }
        for i, it in enumerate(items[:60])
    ]
    prompt = (
        "你是 B2B 销售线索筛选助手。"
        f"目标客户：行业={industry or '不限'}，地域={region or '不限'}，公司类型={company_type or '不限'}。\n"
        "下面是搜索到的候选列表（JSON）。请挑出真实、相关、可联系的潜在 B2B 客户公司：\n"
        "- 保留：真实企业/门店/公司，行业与地域相关，有可联系线索（电话/地址/清晰业务）。\n"
        "- 剔除：门户网站、黄页、招聘/新闻/百科/论坛、无关行业、明显不是公司的结果、重复项。\n"
        '只输出 JSON（不要其它文字）：{"keep":[{"i":0,"reason":"..."}],"drop":[{"i":1,"reason":"..."}]}\n'
        "候选列表：" + json.dumps(brief, ensure_ascii=False)
    )
    try:
        reply = ai.chat([{"role": "user", "content": prompt}], temperature=0.1, max_tokens=2000)
        data = ai.extract_json(reply)
        rows = data.get("keep") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            return list(range(len(items))), "AI 返回无法解析，已保留全部结果"
        keep: list[int] = []
        for row in rows:
            idx = row.get("i") if isinstance(row, dict) else row
            if isinstance(idx, int) and 0 <= idx < len(items):
                keep.append(idx)
        keep = sorted(set(keep))
        return keep, f"AI 筛选：保留 {len(keep)}/{len(items)} 条"
    except Exception as e:  # noqa: BLE001
        return list(range(len(items))), f"AI 筛选失败（{e}），已保留全部结果"


def auto_mine(
    industry: str = "",
    region: str = "",
    company_type: str = "",
    keywords: list[str] | None = None,
    backend: str = "agent",
    group_name: str = "",
    use_ai: bool = True,
    num: int = 10,
    max_items: int = 60,
    backends: list[str] | None = None,
) -> dict:
    """一键获客：搜索 → AI 筛选 → 去重 → 存入线索库（自动按线索组命名）。"""
    from . import search

    if not (industry or region):
        raise ValueError("请至少填写目标行业或地域")

    # 选择搜索后端：优先用前端勾选的一组；否则用单个 backend（agent 则自动挑已配置后端）
    backend_list = [b for b in (backends or []) if b and b != "agent"]
    if not backend_list:
        if backend and backend != "agent":
            backend_list = [backend]
        else:
            first = _first_configured_backend()
            if not first:
                raise ValueError(
                    "没有可用的搜索源；请先在「⚙️ 设置」里填写天眼查/高德/CNBizAPI 的 Key，"
                    "或在获客弹窗里点击启用搜索源"
                )
            backend_list = [first]

    queries = search.build_queries(industry, region, company_type, keywords)
    flat: list[dict] = []
    errors: list[str] = []
    for b in backend_list:
        try:
            results = search.run_search(b, queries, max(int(num), 5))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{b} 不可用（{e}）")
            continue
        for q, rows in results.items():
            for r in rows or []:
                flat.append({**r, "backend": b, "query": q})
    if not flat:
        raise ValueError("搜索失败：" + "；".join(errors) if errors else "没有搜索到结果")

    seen: set[str] = set()
    uniq: list[dict] = []
    for r in flat:
        name = (r.get("company") or r.get("title") or r.get("name") or "").strip()
        if name and name not in seen:
            seen.add(name)
            uniq.append(r)
        if len(uniq) >= max_items:
            break

    if use_ai:
        keep, note = screen_items(uniq, industry, region, company_type)
    else:
        keep, note = list(range(len(uniq))), "未启用 AI 筛选"
    selected = [uniq[i] for i in keep]

    label = (group_name or "").strip() or f"{industry or '线索'}·{region or ''}·{date.today().isoformat()}"
    label = label.strip("·") or f"线索·{date.today().isoformat()}"
    group_tag = "组:" + label

    existing = db.fetch_companies()
    added = skipped = 0
    for r in selected:
        payload = result_to_lead(r, industry, region)
        company = payload.pop("company", "")
        if not company:
            continue
        if models.find_duplicate_leads(existing, company):
            skipped += 1
            continue
        payload["tags"] = [t for t in (r.get("backend", ""), group_tag) if t]
        lead = new_lead(company, **payload)
        db.insert_lead(lead)
        existing.append({"id": lead["id"], "company": company})
        added += 1

    try:
        log_search(" / ".join(queries[:3]), len(flat), added, industry, region)
    except Exception:  # noqa: BLE001
        pass

    if errors:
        note = (note + "；" if note else "") + "；".join(errors)

    return {
        "group": group_tag,
        "group_label": label,
        "backend": "+".join(backend_list),
        "queries": queries,
        "scanned": len(flat),
        "unique": len(uniq),
        "kept": len(selected),
        "added": added,
        "skipped": skipped,
        "note": note,
    }


# --------------------------------------------------------------------------- #
# 登录 / 多用户
# --------------------------------------------------------------------------- #
_SESSIONS: dict[str, dict] = {}   # token -> {"username", "role"}（内存会话，重启即失效）
_ITERATIONS = 100_000


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _ITERATIONS).hex()


def ensure_admin() -> None:
    """首次启动时创建默认 admin 用户（密码来自 env，默认 admin123）。"""
    if db.count_users() == 0:
        salt = secrets.token_hex(16)
        db.insert_user("admin", _hash_password(config.admin_password(), salt), salt, models.ROLE_ADMIN)


def authenticate(username: str, password: str) -> dict | None:
    """校验用户名密码，成功返回 {token, username, role}。"""
    user = db.get_user_by_username(username)
    if not user:
        return None
    if _hash_password(password, user["salt"]) != user["password_hash"]:
        return None
    token = secrets.token_hex(32)
    _SESSIONS[token] = {"username": user["username"], "role": user["role"]}
    return {"token": token, "username": user["username"], "role": user["role"]}


def check_token(token: str | None) -> dict | None:
    return _SESSIONS.get(token or "")


def logout(token: str | None) -> None:
    if token:
        _SESSIONS.pop(token, None)


def create_user(username: str, password: str, role: str = models.ROLE_USER) -> dict:
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")
    if not password:
        raise ValueError("密码不能为空")
    if role not in models.ROLES:
        role = models.ROLE_USER
    if db.get_user_by_username(username):
        raise ValueError(f"用户 \"{username}\" 已存在")
    salt = secrets.token_hex(16)
    db.insert_user(username, _hash_password(password, salt), salt, role)
    return {"username": username, "role": role}


def list_users() -> list[dict]:
    return db.list_users()


def delete_user(username: str) -> bool:
    return db.delete_user(username)


def reset_password(username: str, password: str) -> bool:
    user = db.get_user_by_username(username)
    if not user:
        return False
    salt = secrets.token_hex(16)
    db.update_user_password(username, _hash_password(password, salt), salt)
    return True


# --------------------------------------------------------------------------- #
# AI 触达 / 定时提醒
# --------------------------------------------------------------------------- #
def generate_outreach(lead_id: str, tone: str = "专业", channel: str = "email", use_llm: bool = True) -> dict | None:
    lead = db.get_lead(lead_id)
    if lead is None:
        return None
    return outreach.generate_pitch(lead, tone=tone, channel=channel, use_llm=use_llm)


def reminders() -> dict:
    """按跟进日期把线索分成 逾期 / 今天 / 未来 三组。"""
    today = date.today()
    buckets: dict[str, list] = {"overdue": [], "today": [], "upcoming": []}
    for lead in db.fetch_leads(order="follow_up_date ASC"):
        fd = lead.get("follow_up_date")
        if not fd:
            continue
        try:
            d = datetime.strptime(fd, "%Y-%m-%d").date()
        except ValueError:
            continue
        item = {"lead": lead, "date": fd}
        if d < today:
            buckets["overdue"].append(item)
        elif d == today:
            buckets["today"].append(item)
        else:
            buckets["upcoming"].append(item)
    return buckets


def reminder_notification() -> tuple[str, str] | None:
    """返回 (标题, 内容) 的桌面提醒；没有需要提醒的则返回 None。"""
    r = reminders()
    overdue = r["overdue"]
    today = r["today"]
    if not overdue and not today:
        return None
    lines = []
    if overdue:
        lines.append(f"🔴 已逾期 {len(overdue)} 条：")
        lines += [f"   · {it['lead'].get('company')}（{it['date']}）" for it in overdue[:8]]
    if today:
        lines.append(f"🟡 今天待跟进 {len(today)} 条：")
        lines += [f"   · {it['lead'].get('company')}" for it in today[:8]]
    title = "⏰ B2B 获客雷达 · 跟进提醒"
    return title, "\n".join(lines)


# --------------------------------------------------------------------------- #
# 联系方式提取 / SMTP 邮件发送
# --------------------------------------------------------------------------- #
def enrich_lead(lead_id: str, timeout: int = 12) -> dict | None:
    """抓取线索官网提取电话/邮箱，回填并返回 {lead, found:{phones,emails}, error?}。"""
    lead = db.get_lead(lead_id)
    if lead is None:
        return None
    result = enrich.enrich_lead(lead, timeout)
    error = result.get("error")
    new_phones = [p for p in result.get("phones", []) if p]
    new_emails = [e for e in result.get("emails", []) if e]
    changes: dict = {}
    if not error:
        # 抓取成功（即使没提取到）也记录来源，便于交叉验证
        changes["sources"] = list(lead.get("sources") or []) + [
            {"name": "官网抓取", "url": result.get("url", ""), "trusted": True}
        ]
    if new_phones:
        existing = [p for p in (lead.get("phone") or "").replace("；", ";").split(";") if p.strip()]
        changes["phone"] = "; ".join((existing + [p for p in new_phones if p not in existing])[:5])
    if new_emails:
        existing = [e for e in (lead.get("email") or "").replace("；", ";").split(";") if e.strip()]
        changes["email"] = "; ".join((existing + [e for e in new_emails if e not in existing])[:5])
    if changes:
        update_lead(lead_id, changes)
    return {
        "lead": db.get_lead(lead_id),
        "found": {"phones": new_phones, "emails": new_emails},
        "error": error,
    }


def enrich_many(limit: int = 20) -> dict:
    """批量抓取「有官网但缺电话或邮箱」的线索，回填联系方式。"""
    candidates = [
        l for l in db.fetch_leads(order="id ASC")
        if l.get("website") and (not l.get("phone") or not l.get("email"))
    ][:limit]
    done = found = errors = 0
    for lead in candidates:
        r = enrich_lead(lead["id"])
        if r is None:
            continue
        done += 1
        if r["found"]["phones"] or r["found"]["emails"]:
            found += 1
        if r["error"]:
            errors += 1
    return {"done": done, "found": found, "errors": errors, "total": len(candidates)}


def send_pitch(lead_id: str, to: str = "", tone: str = "专业", use_llm: bool = True) -> dict | None:
    """生成开发信并通过 SMTP 发送。返回 {to, subject, company}；线索不存在返回 None。"""
    lead = db.get_lead(lead_id)
    if lead is None:
        return None
    to = (to or "").strip()
    if not to:
        emails = [e.strip() for e in (lead.get("email") or "").replace("；", ";").replace(",", ";").split(";") if e.strip()]
        if not emails:
            raise ValueError("线索没有邮箱，请先「提取联系方式」或手动填写收件邮箱")
        to = emails[0]
    pitch = outreach.generate_pitch(lead, tone=tone, channel="email", use_llm=use_llm)
    mailer.send_email(to, pitch["subject"], pitch["body"])
    return {"to": to, "subject": pitch["subject"], "company": lead.get("company")}
