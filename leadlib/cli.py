"""B2B 获客雷达 · 命令行入口。

用法示例：
  python leadradar.py serve                                     # 启动 Web 管理服务
  python leadradar.py add --company "深圳市XX科技有限公司" --industry 智能家居 --region 深圳
  python leadradar.py query --industry 智能家居 --region 深圳
  python leadradar.py update --id <uuid前缀> --status contacted --notes "已发邮件"
  python leadradar.py export --format xlsx
  python leadradar.py stats
  python leadradar.py search --industry 智能家居 --region 深圳
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config, models, notify, report, search, service


# --------------------------------------------------------------------------- #
# 展示辅助
# --------------------------------------------------------------------------- #
def _print_lead(r: dict, show_id: bool = True) -> None:
    icon = models.credibility_icon(r.get("credibility", 0))
    status = models.STATUS_LABELS.get(r.get("status", "?"), r.get("status", "?"))
    print(f"\n{icon} [{status}] {r.get('company', '?')}")
    if r.get("business"):
        print(f"   业务：{r['business']}")
    if r.get("industry") or r.get("region"):
        print(f"   行业：{r.get('industry', '?')} | 地域：{r.get('region', '?')}")
    if r.get("website"):
        print(f"   🌐 {r['website']}")
    if r.get("phone"):
        print(f"   📞 {r['phone']}")
    if r.get("email"):
        print(f"   ✉️ {r['email']}")
    if r.get("address"):
        print(f"   📍 {r['address']}")
    for c in r.get("contacts") or []:
        bits = [str(c.get(k, "")) for k in ("name", "title", "phone", "email", "wechat", "linkedin") if c.get(k)]
        if bits:
            print(f"   👤 {' | '.join(bits)}")
    if r.get("follow_up_date"):
        print(f"   ⏰ 跟进：{r['follow_up_date']}")
    if r.get("tags"):
        print(f"   🏷️ {' '.join('#' + t for t in r['tags'])}")
    if r.get("notes"):
        print(f"   📝 {r['notes']}")
    if show_id:
        print(f"   可信度：{r.get('credibility', 0)}/3 | ID：{r.get('id', '?')[:8]}")


def _parse_contact(spec: str) -> dict:
    """解析联系人：'姓名,职位,电话,邮箱,微信,linkedin'（逗号分隔，缺省留空）。"""
    parts = [p.strip() for p in spec.split(",")]
    keys = ["name", "title", "phone", "email", "wechat", "linkedin"]
    return {keys[i]: (parts[i] if i < len(parts) else "") for i in range(len(keys))}


def _parse_source(spec: str) -> dict:
    """解析来源：'名称,url'。"""
    parts = [p.strip() for p in spec.split(",", 1)]
    return {"name": parts[0], "url": parts[1] if len(parts) > 1 else "", "trusted": True}


def _read_items(path: Path) -> list[dict] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"❌ 无法读取文件：{e}")
        return None
    items = raw.get("leads", raw) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        print("❌ 数据格式错误：需要 {'leads': [...]} 或 JSON 数组")
        return None
    return items


# --------------------------------------------------------------------------- #
# 子命令
# --------------------------------------------------------------------------- #
def cmd_add(args) -> None:
    sources = [{"name": s, "url": "", "trusted": True} for s in (args.source or [])]
    contacts = [_parse_contact(c) for c in (args.contact or [])]
    data = {
        "company": args.company,
        "business": args.business,
        "industry": args.industry,
        "region": args.region,
        "website": args.website,
        "phone": args.phone,
        "email": args.email,
        "address": args.address,
        "sources": sources,
        "contacts": contacts,
        "tags": list(args.tag or []),
        "notes": args.notes,
    }
    try:
        lead = service.create_lead(data)
    except service.LeadExistsError as e:
        print(f"⚠️ {e}")
        return
    except ValueError as e:
        print(f"❌ {e}")
        return
    print(f"✅ 线索已保存（共 {service.count_leads()} 条）")
    _print_lead(lead)


def cmd_import(args) -> None:
    items = _read_items(Path(args.file))
    if items is None:
        return
    added, total = service.import_items(items)
    print(f"✅ 导入完成：新增 {added} 条，跳过重复，总计 {total} 条")


def cmd_query(args) -> None:
    results = service.list_leads(
        industry=args.industry, region=args.region, status=args.status,
        company=args.company, tag=args.tag,
        credibility=args.credibility, keyword=args.keyword,
        limit=args.limit,
    )
    total = service.count_leads()
    print(f"🔍 共 {len(results)} 条线索（总计 {total} 条）")
    for r in results:
        _print_lead(r)


def cmd_update(args) -> None:
    lead_id = service.resolve_lead_id(args.id)
    if not lead_id:
        print(f"❌ 未找到 ID：{args.id}")
        return
    lead = service.get_lead(lead_id)
    changes: dict = {}
    if args.status:
        changes["status"] = args.status
    if args.phone is not None:
        changes["phone"] = args.phone
    if args.email is not None:
        changes["email"] = args.email
    if args.notes is not None:
        changes["notes"] = args.notes
    if args.credibility is not None:
        changes["credibility"] = args.credibility
    if args.follow_up:
        changes["follow_up_date"] = args.follow_up
    if args.add_tag or args.remove_tag:
        tags = list(lead.get("tags") or [])
        for t in args.add_tag or []:
            if t not in tags:
                tags.append(t)
        tags = [t for t in tags if t not in (args.remove_tag or [])]
        changes["tags"] = tags
    if args.add_contact:
        changes["contacts"] = list(lead.get("contacts") or []) + [_parse_contact(args.add_contact)]
    if args.add_source:
        changes["sources"] = list(lead.get("sources") or []) + [_parse_source(args.add_source)]
    updated = service.update_lead(lead_id, changes)
    if updated is None:
        print(f"❌ 未找到 ID：{args.id}")
        return
    print(f"✅ 已更新：{updated.get('company')}")
    _print_lead(updated)


def cmd_delete(args) -> None:
    lead_id = service.resolve_lead_id(args.id)
    if not lead_id or not service.delete_lead(lead_id):
        print(f"❌ 未找到 ID：{args.id}")
        return
    print(f"✅ 已删除 1 条，剩余 {service.count_leads()} 条")


def cmd_export(args) -> None:
    fmt = args.format or "csv"
    try:
        out = service.export(fmt, output=Path(args.output) if args.output else None)
    except ValueError as e:
        print(f"⚠️ {e}")
        return
    print(f"✅ 已导出 → {out}")


def cmd_stats(args) -> None:
    print(report.render_stats(service.list_leads()))


def cmd_existing(args) -> None:
    names = service.existing_companies(args.industry, args.region)
    print(f"📋 该条件下已有 {len(names)} 家公司（搜索时跳过）：")
    for n in names:
        print(f"   - {n}")
    print("---EXISTING_START---")
    for n in names:
        print(n)
    print("---EXISTING_END---")


def cmd_check_dupes(args) -> None:
    matches = service.find_duplicates(args.company)
    if matches:
        print(f"⚠️ 找到 {len(matches)} 条相似记录：")
        for m in matches:
            print(f"   [{m.get('id', '?')[:8]}] {m.get('company')} | {m.get('region', '')} | {m.get('status', '')}")
    else:
        print("✅ 无重复记录")


def cmd_search(args) -> None:
    queries = search.build_queries(args.industry, args.region, args.company_type, args.keyword)
    print("🔍 生成搜索词：")
    for i, q in enumerate(queries, 1):
        print(f"   {i}. {q}")

    if args.backend == "agent":
        print("\n🤖 Agent 模式：在 DSH 中由 Agent 按 SKILL.md 流程执行 web_search / web_fetch 完成获客。")
        names = service.existing_companies(args.industry, args.region)
        if names:
            print(f"\n📋 已有 {len(names)} 家公司（搜索时跳过）：")
            for n in names:
                print(f"   - {n}")
        return

    print(f"\n⏳ 正在用 {args.backend} 后端联网搜索……")
    try:
        result_map = search.run_search(args.backend, queries, args.num)
    except Exception as e:  # noqa: BLE001
        print(f"❌ 搜索失败：{e}")
        return
    for q, results in result_map.items():
        print(f"\n▶ {q}（{len(results)} 条）")
        for r in results:
            print(f"   · {r['title']}")
            detail = r.get("snippet") or r.get("url") or ""
            if detail:
                print(f"     {detail}")


def cmd_log_search(args) -> None:
    service.log_search(args.query, args.results, args.new, args.industry or "", args.region or "")
    print(f"✅ 搜索记录已保存：\"{args.query}\" → {args.results} 条结果，{args.new} 条新线索")


def cmd_search_history(args) -> None:
    entries = service.search_history()
    print(f"📜 搜索历史（共 {len(entries)} 条）：")
    for e in entries:
        print(f"   [{e.get('timestamp', '?')}] {e.get('query')} → {e.get('results', 0)} 结果 / {e.get('new_leads', 0)} 新线索")


def cmd_follow_ups(args) -> None:
    upcoming = service.follow_ups(args.days)
    print(f"⏰ 待跟进线索（未来 {args.days} 天内或已逾期，共 {len(upcoming)} 条）：")
    for item in upcoming:
        mark = "🔴 已逾期" if item["overdue"] else "🟡 待跟进"
        r = item["lead"]
        print(f"   {mark} [{item['date']}] {r.get('company')} | {models.STATUS_LABELS.get(r.get('status', ''), r.get('status', ''))}")


def cmd_demo(args) -> None:
    sample = config.app_root() / "examples" / "sample-leads.json"
    items = _read_items(sample)
    if items is None:
        return
    added, total = service.import_items(items)
    print(f"✅ 已导入示例数据：新增 {added} 条，总计 {total} 条")


def cmd_serve(args) -> None:
    from . import server
    server.serve(
        getattr(args, "host", None),
        getattr(args, "port", None),
        open_browser=not getattr(args, "no_browser", False),
    )


def cmd_sources(args) -> None:
    print("🔌 搜索后端及密钥配置状态：")
    for s in search.sources_status():
        mark = "✅ 已配置" if s["configured"] else "❌ 未配置"
        need = "、".join(s["envs"]) if s["envs"] else "无需密钥"
        print(f"   {mark}  {s['label']:<20}  {need}")


def cmd_enrich(args) -> None:
    if args.id:
        lead_id = service.resolve_lead_id(args.id)
        if not lead_id:
            print(f"❌ 未找到 ID：{args.id}")
            return
        r = service.enrich_lead(lead_id)
        if r is None:
            print(f"❌ 未找到 ID：{args.id}")
            return
        lead = r["lead"]
        print(f"🔎 提取联系方式：{lead.get('company')}")
        if r["error"]:
            print(f"   ⚠️ {r['error']}")
            return
        phones = r["found"]["phones"]
        emails = r["found"]["emails"]
        if phones:
            print(f"   📞 提取到 {len(phones)} 个电话：{', '.join(phones)}")
        if emails:
            print(f"   ✉️ 提取到 {len(emails)} 个邮箱：{', '.join(emails)}")
        if not phones and not emails:
            print("   （官网未发现电话 / 邮箱）")
        _print_lead(lead)
        return
    r = service.enrich_many(args.limit)
    print(f"🔎 批量提取完成：处理 {r['done']} 条，发现联系方式 {r['found']} 条，失败 {r['errors']} 条"
          f"（候选 {r['total']} 条：有官网但缺电话/邮箱）")


def cmd_send(args) -> None:
    print("🔒 发信功能暂未开放，敬请期待")
    print("   （SMTP 发送已预留接口，后续版本开放；当前请用 outreach 生成文案后手动发送）")


def cmd_outreach(args) -> None:
    lead_id = service.resolve_lead_id(args.id)
    if not lead_id:
        print(f"❌ 未找到 ID：{args.id}")
        return
    pitch = service.generate_outreach(lead_id, tone=args.tone, channel=args.channel, use_llm=not args.no_llm)
    if pitch is None:
        print(f"❌ 未找到 ID：{args.id}")
        return
    lead = service.get_lead(lead_id)
    print(f"📧 触达文案 · {lead.get('company')}（{models.CHANNEL_LABELS[args.channel]} / 语气：{args.tone}）")
    if "subject" in pitch:
        print(f"\n主题：{pitch['subject']}\n\n{pitch['body']}")
    else:
        print(f"\n标题：{pitch['title']}\n\n{pitch['content']}")


def cmd_remind(args) -> None:
    r = service.reminders()
    total = sum(len(v) for v in r.values())
    print(f"⏰ 跟进提醒（逾期 {len(r['overdue'])} 条 / 今天 {len(r['today'])} 条 / 未来 {len(r['upcoming'])} 条）：")

    def show(items, mark):
        for it in items:
            lead = it["lead"]
            label = models.STATUS_LABELS.get(lead.get("status", ""), lead.get("status", ""))
            print(f"   {mark} [{it['date']}] {lead.get('company')} | {label}")

    show(r["overdue"], "🔴 已逾期")
    show(r["today"], "🟡 今天")
    show(r["upcoming"], "🟢 未来")
    if total == 0:
        print("   🎉 暂无需要跟进的线索")
    if args.notify:
        msg = service.reminder_notification()
        if msg:
            notify.notify(msg[0], msg[1])
        else:
            print("   （无需弹窗提醒）")


def cmd_user(args) -> None:
    if args.list:
        users = service.list_users()
        print(f"👥 用户列表（共 {len(users)} 个）：")
        for u in users:
            print(f"   [{u.get('role', '?')}] {u.get('username')}")
        return
    if args.delete:
        if service.delete_user(args.delete):
            print(f"✅ 已删除用户：{args.delete}")
        else:
            print(f"❌ 未找到用户：{args.delete}")
        return
    if args.add:
        try:
            u = service.create_user(args.add, args.password or "", args.role or models.ROLE_USER)
        except ValueError as e:
            print(f"❌ {e}")
            return
        print(f"✅ 已创建用户：{u['username']}（{u['role']}）")
        return
    if args.reset:
        if service.reset_password(args.reset, args.password or ""):
            print(f"✅ 已重置密码：{args.reset}")
        else:
            print(f"❌ 未找到用户：{args.reset}")
        return
    print("用法：user --list | --add 用户名 --password 密码 [--role admin|user]"
          " | --delete 用户名 | --reset 用户名 --password 新密码")


# --------------------------------------------------------------------------- #
# argparse 构建
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="leadradar",
        description="B2B 获客雷达 · B2B 精准客户线索挖掘与获客管理",
    )
    sub = parser.add_subparsers(dest="command")

    # serve
    p = sub.add_parser("serve", help="启动 Web 管理服务")
    p.add_argument("--host", default=None, help="监听地址（默认 127.0.0.1）")
    p.add_argument("--port", type=int, default=None, help="端口（默认 8000）")
    p.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")

    # add
    p = sub.add_parser("add", help="新增一条线索")
    p.add_argument("--company", required=True, help="公司名称")
    p.add_argument("--business", help="主营业务")
    p.add_argument("--industry", help="行业")
    p.add_argument("--region", help="地域")
    p.add_argument("--website", help="官网")
    p.add_argument("--phone", help="电话")
    p.add_argument("--email", help="邮箱")
    p.add_argument("--address", help="地址")
    p.add_argument("--source", action="append", help="信息来源名称（可多次）")
    p.add_argument("--contact", action="append", help="联系人：姓名,职位,电话,邮箱,微信,linkedin（可多次）")
    p.add_argument("--tag", action="append", help="标签（可多次）")
    p.add_argument("--notes", help="备注")

    # import
    p = sub.add_parser("import", help="从 JSON 文件导入线索")
    p.add_argument("--file", required=True, help="JSON 文件路径")

    # query
    p = sub.add_parser("query", help="查询线索")
    p.add_argument("--industry")
    p.add_argument("--region")
    p.add_argument("--status", choices=models.STATUSES)
    p.add_argument("--company")
    p.add_argument("--tag")
    p.add_argument("--credibility", type=int, help="可信度下限 0-3")
    p.add_argument("--keyword", help="全文关键词")
    p.add_argument("--limit", type=int, help="最多返回条数")

    # update
    p = sub.add_parser("update", help="更新线索")
    p.add_argument("--id", required=True, help="线索 ID（可只填前几位）")
    p.add_argument("--status", choices=models.STATUSES)
    p.add_argument("--phone")
    p.add_argument("--email")
    p.add_argument("--notes")
    p.add_argument("--credibility", type=int, help="可信度 0-3")
    p.add_argument("--follow-up", help="跟进日期 YYYY-MM-DD")
    p.add_argument("--add-tag", action="append", help="新增标签（可多次）")
    p.add_argument("--remove-tag", action="append", help="移除标签（可多次）")
    p.add_argument("--add-contact", help="新增联系人：姓名,职位,电话,邮箱,微信,linkedin")
    p.add_argument("--add-source", help="新增来源：名称,url")

    # delete
    p = sub.add_parser("delete", help="删除线索")
    p.add_argument("--id", required=True)

    # export
    p = sub.add_parser("export", help="导出线索")
    p.add_argument("--output", help="输出文件路径")
    p.add_argument("--format", choices=["csv", "xlsx"], default="csv", help="导出格式（默认 csv）")

    # stats
    sub.add_parser("stats", help="查看统计")

    # existing
    p = sub.add_parser("existing", help="列出已有公司名（搜索时跳过）")
    p.add_argument("--industry")
    p.add_argument("--region")

    # check-dupes
    p = sub.add_parser("check-dupes", help="查重")
    p.add_argument("--company", required=True)

    # search
    p = sub.add_parser("search", help="联网获客搜索")
    p.add_argument("--industry", help="行业")
    p.add_argument("--region", help="地域")
    p.add_argument("--company-type", help="公司类型（可选）")
    p.add_argument("--keyword", action="append", help="附加关键词（可多次）")
    p.add_argument("--backend", choices=list(search.BACKENDS), default="agent", help="搜索后端（默认 agent）")
    p.add_argument("--num", type=int, default=10, help="每查询返回条数")

    # log-search
    p = sub.add_parser("log-search", help="记录一次搜索")
    p.add_argument("--query", required=True)
    p.add_argument("--results", type=int, required=True)
    p.add_argument("--new", type=int, required=True)
    p.add_argument("--industry")
    p.add_argument("--region")

    # search-history
    sub.add_parser("search-history", help="查看搜索历史")

    # follow-ups
    p = sub.add_parser("follow-ups", help="查看待跟进线索")
    p.add_argument("--days", type=int, default=7, help="未来 N 天内（默认 7）")

    # demo
    sub.add_parser("demo", help="导入示例数据快速体验")

    # sources
    sub.add_parser("sources", help="查看各搜索后端及密钥配置状态")

    # enrich
    p = sub.add_parser("enrich", help="抓取官网提取电话/邮箱")
    p.add_argument("--id", help="线索 ID（可只填前几位）；不填则批量处理")
    p.add_argument("--limit", type=int, default=20, help="批量处理的最大条数（默认 20）")

    # send
    p = sub.add_parser("send", help="通过 SMTP 发送开发信")
    p.add_argument("--id", required=True, help="线索 ID（可只填前几位）")
    p.add_argument("--to", help="收件邮箱（缺省取线索邮箱第一个）")
    p.add_argument("--tone", choices=models.TONES, default="专业", help="语气（默认 专业）")
    p.add_argument("--no-llm", action="store_true", help="强制使用模板（不调用 LLM）")

    # outreach
    p = sub.add_parser("outreach", help="为线索生成开发信/话术")
    p.add_argument("--id", required=True, help="线索 ID（可只填前几位）")
    p.add_argument("--tone", choices=models.TONES, default="专业", help="语气（默认 专业）")
    p.add_argument("--channel", choices=models.CHANNELS, default="email", help="渠道（默认 email）")
    p.add_argument("--no-llm", action="store_true", help="强制使用模板（不调用 LLM）")

    # remind
    p = sub.add_parser("remind", help="待跟进提醒")
    p.add_argument("--notify", action="store_true", help="同时弹桌面提醒框")

    # user
    p = sub.add_parser("user", help="用户管理")
    p.add_argument("--list", action="store_true", help="列出用户")
    p.add_argument("--add", metavar="用户名", help="新增用户（配合 --password）")
    p.add_argument("--delete", metavar="用户名", help="删除用户")
    p.add_argument("--reset", metavar="用户名", help="重置用户密码（配合 --password）")
    p.add_argument("--password", help="密码（配合 --add / --reset）")
    p.add_argument("--role", choices=models.ROLES, help="角色（配合 --add）")

    return parser


def _fix_console_encoding() -> None:
    """Windows 控制台默认 GBK 代码页，无法编码 emoji 会导致 print 崩溃；
    把控制台切到 UTF-8 并让 stdout/stderr 安全输出（中文与 emoji 正常显示）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:  # noqa: BLE001
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def main(argv: list[str] | None = None) -> int:
    _fix_console_encoding()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        if getattr(sys, "frozen", False):
            print("🚀 B2B 获客雷达（免安装版）：启动 Web 管理界面……")
            cmd_serve(args)
            return 0
        parser.print_help()
        return 0

    service.init()

    handlers = {
        "serve": cmd_serve,
        "add": cmd_add,
        "import": cmd_import,
        "query": cmd_query,
        "update": cmd_update,
        "delete": cmd_delete,
        "export": cmd_export,
        "stats": cmd_stats,
        "existing": cmd_existing,
        "check-dupes": cmd_check_dupes,
        "search": cmd_search,
        "log-search": cmd_log_search,
        "search-history": cmd_search_history,
        "follow-ups": cmd_follow_ups,
        "demo": cmd_demo,
        "sources": cmd_sources,
        "enrich": cmd_enrich,
        "send": cmd_send,
        "outreach": cmd_outreach,
        "remind": cmd_remind,
        "user": cmd_user,
    }
    handlers[args.command](args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
