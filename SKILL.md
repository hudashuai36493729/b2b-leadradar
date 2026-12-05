---
name: leadradar
description: "📡 B2B 获客雷达 · B2B 精准客户线索挖掘与获客管理。按行业/产品/地域搜索目标公司，多渠道交叉验证，提取联系方式（如有），构建并管理客户线索库，跟进跟进状态。适用于找客户、销售线索收集、市场调研、竞品分析。| B2B lead generation & prospecting — find customers, sales leads, contact extraction, market research."
---

> **🎯 环境说明（OpenClaw / DSH 双端）**
> - 数据落盘：本技能通过 `python leadradar.py ...` 管理线索，数据存 SQLite 单文件
>   `leadradar.db`（默认在 `$DSH_WORKSPACE/memory/lead-data/` 或 `~/.openclaw/workspace/memory/lead-data/`），
>   亦可用 `LEADRADAR_DATA_DIR` 环境变量指定；旧版 `leads.json` 首次启动自动迁移。
> - 若脚本不在当前目录，请先定位到本技能根目录（含 `leadradar.py` 的目录）再运行。
> - 🔑 **密钥（演示版）**：本软件不内置企业数据，搜索需天眼查 Token（`TYC_TOKEN`，必填）与可选高德 Key（`AMAP_API_KEY`）。Web 界面首次打开会自动弹出「⚙️ 设置」向导填写；也可直接写 `.env` 或设环境变量（`python leadradar.py sources` 查看各源配置状态）。

# 📡 B2B 获客雷达 · 精准客户线索挖掘

按行业/产品/地域搜索目标公司，多渠道交叉验证，提取联系方式，构建客户线索库。

## 🧩 功能概览

B2B 获客雷达是一套 **精准 B2B 客户线索挖掘工具**，按行业、产品、地域搜索目标公司，多渠道验证，提取联系方式。

**核心功能：**
- **📡 智能搜索** — 按行业、产品、地域、公司类型等多维度搜索目标公司，支持 Serper/Bing/企查查/天眼查/LinkedIn/CNBizAPI/高德地图 八种搜索源
- **🚀 一键获客（AI 自动筛选）** — 配置 AI Key 后，点「获客」自动完成「联网搜索 → 去重 → AI 逐条筛选真实客户 → 按线索组命名入库」，无需人工逐条判断
- **🔀 多渠道验证** — 官网、企查查、招聘、新闻、社交等多来源交叉验证公司信息
- **📮 联系方式提取** — 抓取公司官网，正则提取电话、邮箱等联系方式（仅公开信息）
- **🗂️ 客户库管理** — 线索分类保存、跟进状态追踪
- **📧 AI 触达** — 自动生成开发信 / 微信话术 / 电话开场白（内置模板 + 大模型）
- **📨 邮件发送** — 🔒 暂未开放（SMTP 接口已预留，后续开放）
- **⏰ 定时提醒** — 基于跟进日期做逾期提醒、桌面弹窗
- **🔐 登录鉴权**（可选）— 多用户、管理员 / 普通用户角色
- **🔍 竞品分析** — 自动分析竞品动态、生成行业画像

## 命令速查

```
python leadradar.py serve      # 启动 Web 管理界面（http://127.0.0.1:8000，可 --no-browser）
python leadradar.py add        # 新增线索
python leadradar.py import     # 从 JSON 导入
python leadradar.py query      # 查询线索
python leadradar.py update     # 更新线索状态/跟进
python leadradar.py delete     # 删除线索
python leadradar.py export     # 导出 CSV / Excel
python leadradar.py stats      # 统计
python leadradar.py existing   # 列出已有公司（搜索时跳过）
python leadradar.py check-dupes # 查重
python leadradar.py search     # 生成搜索词 / 联网搜索（agent/serper/bing/qcc/tyc/linkedin/cnbiz/amap）
python leadradar.py sources    # 查看各搜索源密钥配置状态
python leadradar.py enrich     # 抓官网提取电话/邮箱（--id 单条 / 无 --id 批量）
python leadradar.py outreach   # 生成开发信 / 话术（--id --tone --channel --no-llm）
python leadradar.py send       # 🔒 暂未开放（SMTP 发送开发信）
python leadradar.py remind     # 查看跟进提醒（--notify 弹桌面通知）
python leadradar.py user       # 管理用户（--list/--add/--delete/--reset）
python leadradar.py log-search # 记录一次搜索
python leadradar.py search-history # 查看搜索历史
python leadradar.py follow-ups # 查看待跟进线索
```

## 线索数据格式

```json
{
  "leads": [
    {
      "id": "uuid",
      "company": "深圳市XX科技有限公司",
      "business": "主营业务描述",
      "industry": "智能家居",
      "region": "深圳",
      "website": "xxx.com",
      "phone": "",              // 公开联系方式，没有留空
      "email": "",              // 公开联系方式，没有留空
      "address": "",
      "contacts": [             // 可挂多个联系人
        {"name": "张三", "title": "销售总监", "phone": "", "email": "", "wechat": "", "linkedin": ""}
      ],
      "sources": [              // 信息来源（交叉验证）
        {"name": "企查查", "url": "...", "trusted": true}
      ],
      "credibility": 2,         // 可信度 0-3
      "status": "new",          // new / contacted / qualified / disqualified / won / lost
      "tags": ["重点"],
      "follow_up_date": "2026-12-05",
      "created_at": "2026-05-30T17:00:00+08:00",
      "updated_at": "2026-05-30T17:00:00+08:00",
      "notes": ""
    }
  ]
}
```

## 工作流程

### 1️⃣ 客户搜索（核心）

用户指定：**做什么**（行业/产品）+ **在哪**（地域），可选：**公司类型**。

**搜索策略（自动构建多角度查询）：**

```python
queries = [
    "深圳 智能家居 公司 企业名录",          # 通用名录
    "深圳 智能家居 公司 名单",             # 名单
    "深圳 智能家居 公司 官网",             # 官网
    "智能家居 深圳 供应商 厂家",            # 供应商
    "2025 深圳 智能家居 企业 排名",         # 排名/榜单
    "智能家居 深圳 site:qcc.com",          # 定向企查查
]
```

**执行步骤：**

```
① 请求解析 → 构建搜索词列表
   ├─ 查已有公司名录 → python leadradar.py existing --industry 行业 --region 地域
   ├─ 跳过已收录的公司（避免重复）
② web_search × 3-5 次（不同关键词、渠道）
   ├─ 跳过已有名录中的公司
③ 汇总并去重（同一公司多来源合并）
   ├─ 再次过滤已收录公司
④ 只对新公司 → web_fetch 官网 / 来源页面
   ├─ 提取：主营业务 / 联系方式（如有）/ 地址
⑤ 保存到线索库（SQLite）+ 输出报告
```

> 🔁 **去重关键词：** 每次搜索前先查已有名录，web_fetch 只花在新公司上，不浪费时间爬已找到的。

> 🔢 **输出限制：** 每次搜索最多输出 **10 家客户**，避免结果过载。如需查询更多公司，请让用户再找一轮。

### 2️⃣ 联系方式提取

| 位置 | 提取方式 | 备注 |
|------|----------|------|
| 官网 | web_fetch 首页 + 联系页面 | 找 "contact" "联系我们" 页 |
| 企业名录 | 搜索结果摘要 / 详情页 | 部分名录带电话 |
| 招聘网站 | 招聘信息中的公司地址、邮箱 | 不同角度查看公司信息 |
| 行业门户 | 供应商/厂家页 | 通常带电话 |

> ⚠️ 只提取 **公开可查** 的联系方式。没有就留空，不猜测、不推断。

> 💡 **本地自动提取（独立 exe / 代码版可用）**：线索有官网时，可运行
> `python leadradar.py enrich --id <线索ID>`（或 Web 界面点「🔎」按钮），程序会自动抓取官网首页、
> 正则提取电话 / 邮箱并回填到该线索，无需手动 web_fetch。

### 3️⃣ 可信度评分

| 分数 | 条件 | 示例 |
|:---:|------|------|
| 3 ⭐⭐⭐ | 3+ 独立来源验证 | 企查查 + 官网 + 招聘 |
| 2 ⭐⭐⭐ | 2 个来源 | 官网 + 名录 |
| 1 ⭐⭐⭐ | 1 个来源 | 仅出现在某个名录 |
| 0 ⭐⭐ | 来源不可查 | 论坛帖子提到 |

### 4️⃣ 线索管理

- 查询已有线索 → `python leadradar.py query --industry 行业 --region 地域`
- 更新跟进状态 → `python leadradar.py update --id <uuid> --status contacted`
- 导出 CSV → `python leadradar.py export`
- 统计 → `python leadradar.py stats`

## 输出格式

```
📡 B2B 获客雷达 客户线索报告

🔍 搜索条件：深圳 智能家居
📡 搜索策略：企业名录 ×1 / 官网 ×1 / 供应商 ×1 / 行业榜单 ×1
📊 共发现：12 家（去重后 8 家 | 新线索 8 条）

⭐⭐⭐ 高可信度（3 分）
1. 深圳市XX智能科技有限公司
   → 官网：xxx.com
   → 业务：智能家居控制系统 · 成立于 2015 · 50-200 人
   → 📞 0755-XXXXXXXX
   → ✉️ info@xx.com
   → 📍 深圳市南山区科技园
   → 来源：企查查✅ 官网✅ 招聘✅

2. 深圳市XX物联网技术有限公司
   → 官网：xxx.com
   → 业务：智能家居解决方案 · 2018 成立
   → 📞 （未公开）
   → 来源：官网✅ 行业门户✅

⭐⭐ 中等可信度（1-2 分）
3. ...

💡 建议：优先联系高可信度线索。联系方式为公开渠道的，可通过官网表单进一步触达。
📋 以上是前 10 家客户，如需要查询更多公司请告知。
```

## 常见搜索场景

| 你说 | 搜索策略 |
|------|----------|
| "找深圳做智能家居的公司" | 智能家居 深圳 企业 + 深圳 智能家居 名录 + 深圳 智能家居 协会 会员 + 深圳 Amazon 卖家 名单 |
| "搜索做 AI 客服的公司" | AI 客服 公司 + 智能客服 企业 排名 + AI 客服 SaaS 厂商 |
| "广州的电子元器件供应商" | 广州 电子元器件 供应商 + 广州 电子元器件 厂家 + 广州 电子元器件 代理商 |
| "找上海做 SaaS 的公司" | 上海 SaaS 企业 名录 + 上海 SaaS 公司 2025 + 上海 企业服务 SaaS 厂商 |

## ⚠️ 使用注意

1. **公开数据原则** — 只搜索公开信息，不爬取付费墙、不越权
2. **联系方式有限** — 大部分公司不公开个人手机，官网表单是主要触达方式
3. **不要过度搜索** — 同一家公司不要反复搜，避免被封
4. **数据时效** — 公开信息可能过时，建议先通过官网验证
