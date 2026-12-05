"""统计与导出（CSV / Excel）。"""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import config, models

# CSV 列（中文表头 -> 字段名）
CSV_COLUMNS = [
    ("公司名称", "company"),
    ("主营业务", "business"),
    ("地域", "region"),
    ("行业", "industry"),
    ("官网", "website"),
    ("电话", "phone"),
    ("邮箱", "email"),
    ("地址", "address"),
    ("联系人", "contacts"),
    ("可信度", "credibility"),
    ("状态", "status"),
    ("标签", "tags"),
    ("跟进日期", "follow_up_date"),
    ("备注", "notes"),
]


def build_stats(leads: list[dict]) -> dict:
    total = len(leads)
    return {
        "total": total,
        "status": Counter(r.get("status", "unknown") for r in leads),
        "industry": Counter(r.get("industry") or "未分类" for r in leads),
        "region": Counter(r.get("region") or "未知" for r in leads),
        "credibility": Counter(r.get("credibility", 0) for r in leads),
        "has_phone": sum(1 for r in leads if r.get("phone")),
        "has_email": sum(1 for r in leads if r.get("email")),
        "has_contact": sum(1 for r in leads if r.get("contacts")),
        "has_follow_up": sum(1 for r in leads if r.get("follow_up_date")),
    }


def render_stats(leads: list[dict]) -> str:
    s = build_stats(leads)
    lines = ["📊 B2B 获客雷达 · 统计", ""]
    lines.append(f"   线索总数：{s['total']}")

    lines.append("\n   📋 状态分布：")
    for status, cnt in s["status"].most_common():
        label = models.STATUS_LABELS.get(status, status)
        lines.append(f"      {label}({status}): {cnt}")

    lines.append("\n   🏭 行业分布 (Top 5)：")
    for ind, cnt in s["industry"].most_common(5):
        lines.append(f"      {ind}: {cnt}")

    lines.append("\n   📍 地域分布 (Top 5)：")
    for reg, cnt in s["region"].most_common(5):
        lines.append(f"      {reg}: {cnt}")

    lines.append("\n   🌟 可信度分布：")
    for level in sorted(s["credibility"].keys(), reverse=True):
        lines.append(f"      {models.credibility_icon(level)} {level}/3: {s['credibility'][level]}")

    total = s["total"] or 1
    lines.append("\n   📞 联系方式覆盖：")
    lines.append(f"      有电话: {s['has_phone']}/{total}")
    lines.append(f"      有邮箱: {s['has_email']}/{total}")
    lines.append(f"      有联系人: {s['has_contact']}/{total}")
    lines.append(f"      有跟进日期: {s['has_follow_up']}/{total}")
    return "\n".join(lines)


def _row_values(lead: dict) -> list:
    def fmt_cell(value):
        if isinstance(value, list):
            if not value:
                return ""
            if all(isinstance(x, dict) for x in value):
                # contacts / sources
                if "name" in value[0] and "title" in value[0]:
                    return "; ".join(f"{c.get('name', '')}({c.get('title', '')})" for c in value)
                if "url" in value[0]:
                    return "; ".join(x.get("name", "") for x in value)
            return "; ".join(str(x) for x in value)
        if isinstance(value, dict):
            return "; ".join(f"{k}={v}" for k, v in value.items() if v)
        return "" if value is None else value

    out = []
    for _, field in CSV_COLUMNS:
        if field == "status":
            raw = lead.get("status", "")
            out.append(models.STATUS_LABELS.get(raw, raw))
        elif field == "credibility":
            out.append(models.credibility_icon(lead.get("credibility", 0)))
        else:
            out.append(fmt_cell(lead.get(field, "")))
    return out


def export_csv(leads: list[dict], output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([name for name, _ in CSV_COLUMNS])
        for lead in leads:
            writer.writerow(_row_values(lead))
    return output


def export_xlsx(leads: list[dict], output: Path) -> Path:
    """导出 Excel；未安装 openpyxl 时抛异常，由调用方兜底为 CSV。"""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "客户线索"
    headers = [name for name, _ in CSV_COLUMNS]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for lead in leads:
        ws.append(_row_values(lead))
    for idx, (_, field) in enumerate(CSV_COLUMNS, start=1):
        ws.column_dimensions[chr(64 + idx)].width = 18
    output.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)
    return output


def default_export_path(fmt: str) -> Path:
    stamp = datetime.now(models.TZ).strftime("%Y%m%d")
    ext = "xlsx" if fmt == "xlsx" else "csv"
    return config.export_dir() / f"leads-{stamp}.{ext}"
