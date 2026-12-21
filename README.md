# 📡 B2B 获客雷达 · B2B 精准客户线索挖掘与获客管理

仿照 [kobenfang/BigLead](https://github.com/kobenfang/BigLead) 的核心思路（**Agent 联网获客 + Python 线索库管理**），自制的一套更强、更模块化的 **B2B 自动获客软件**。

> 与 BigLead 的区别：数据模型更丰富（多联系人、标签、跟进日期、完整销售漏斗状态）、**SQLite 数据库 + REST API + Web 管理界面**、代码拆分为可复用模块（DB / 服务层 / API / CLI 分层）、多搜索源（Serper/Bing/企查查/天眼查/LinkedIn/CNBizAPI/高德地图）、**一键获客（搜索 → AI 自动筛选 → 分组入库）**、官网联系方式提取（抓官网回填电话/邮箱）、AI 触达（自动写开发信）、SMTP 邮件发送、定时跟进提醒、登录鉴权与多用户、**Web 端密钥设置向导（演示版：使用者首次打开填入自己的天眼查/高德/AI Key 即可用）**、支持 Excel 导出。

> 📖 想先了解项目全貌（背景、架构、设计取舍）？看 [项目介绍](docs/项目介绍.md)。

📦 **下载**：[GitHub Release 下载](https://github.com/hudashuai36493729/b2b-leadradar/releases/latest)

🖥️ **在线演示**：[https://hudashuai36493729.github.io/b2b-leadradar/](https://hudashuai36493729.github.io/b2b-leadradar/)（Web 管理界面展示版）

## 它是什么

- **获客（找客户）**：按「行业 / 产品 / 地域 / 公司类型」联网搜索目标公司，多渠道交叉验证，提取公开联系方式（官网、企查查、招聘、行业门户等）。
- **管客户（线索库）**：把找到的客户沉淀成 SQLite 线索库，管理跟进状态、标签、跟进日期，导出 CSV/Excel，看统计。
- **看板（Web 界面）**：自带一个可视化管理界面，增删改查、筛选、一键导出、智能获客、待跟进提醒，全部在浏览器里完成。

## 本地运行

> 💡 只想看看界面、不想装环境？直接点顶部的 **[在线演示](https://hudashuai36493729.github.io/b2b-leadradar/)**（GitHub Pages 展示版，打开即看）。
> 以下步骤是**在本地运行完整版**（需要 Python 3，含后端与 SQLite 数据库），`127.0.0.1` 只对运行它的本机有效，别人打不开。

无需安装任何第三方依赖即可运行（仅标准库）：

```bash
# 启动 Web 管理界面，在本地浏览器打开 http://127.0.0.1:8000
python leadradar.py serve

# 查看命令行帮助
python leadradar.py --help

# 导入示例数据快速体验
python leadradar.py demo

# 查一条线索
python leadradar.py query --industry 智能家居

# 看统计
python leadradar.py stats

# 导出 CSV
python leadradar.py export
```

> 也可以用 `python -m leadlib.cli`，或 `pip install -e .` 后直接敲 `leadradar` 命令。

## 🔑 首次使用：填入 API 密钥（演示版）

> 本软件是**能力展示版（阉割版）**：不内置任何企业数据，也不预置任何 API Key。搜索前需要填入你自己的密钥。

**在 Web 界面里操作**：首次打开会自动弹出「🔑 设置 API 密钥」窗口（顶栏「⚙️ 设置」可随时再打开）。填入天眼查 Token（必填）→ 可选填高德 Key / Serper Key / **AI API Key** → 点「保存并开始」。保存后**立即生效，无需重启**。

| 密钥 | 是否必填 | 用途 | 获取地址 |
| --- | --- | --- | --- |
| 天眼查 Token（`TYC_TOKEN`） | ✅ 必填 | 企业搜索 | https://open.tianyancha.com → 我的应用 → 创建应用 → 获取 Token（企业搜索接口需在应用内开通额度） |
| 高德地图 Key（`AMAP_API_KEY`） | 可选 | POI 搜索，返回电话 | https://lbs.amap.com → 应用管理 → 创建应用 → 添加 Key（服务平台选「Web服务」） |
| Serper Key（`SERPER_API_KEY`） | 可选 | 补全官网 / LinkedIn | https://serper.dev 注册获取 |
| AI API Key（`LEADRADAR_LLM_KEY`） | 可选（一键获客需要） | AI 自动筛选客户、生成开发信 | DeepSeek https://platform.deepseek.com（默认）、OpenAI 或任意 OpenAI 兼容接口；接口地址/模型可在设置里改（`LEADRADAR_LLM_BASE` / `LEADRADAR_LLM_MODEL`） |

- 密钥保存位置：源码模式写项目根 `.env`，exe 模式写 exe 同目录 `.env`（`.env` 已加入 `.gitignore`，不会泄露）。
- 所有线索保存在本地 `leadradar.db`（SQLite），不会上传到任何服务器。
- 点顶栏「❓ 说明」可随时查看本页说明与各 Key 的申请入口。

## Web 管理界面

`python leadradar.py serve` 启动后，访问 http://127.0.0.1:8000 即可：

- 📊 **统计看板**：线索总数、已确认、待跟进、已成交、有电话/邮箱数一屏尽览；
- 🔍 **筛选查询**：按关键词、行业、地域、状态实时过滤，分页浏览；
- ➕ **增删改查**：弹窗式新增/编辑线索（支持多联系人、标签、跟进日期）；
- 🚀 **智能获客**：填入行业 + 地域，一键生成搜索词并联网搜索（serper/bing/企查查/天眼查/LinkedIn/CNBizAPI/高德地图），或交给 Agent 执行；**勾选「🤖 一键获客」后自动完成「搜索 → AI 筛选 → 存入线索库并分组」**（需先在设置里填写 AI API Key）；
- 🗂️ **线索库 / 分组**：获客搜到的公司可一键「创建一组线索」，自动存入线索库并打上分组标签；左侧「🗂️ 线索库」按分组查看，点分组即筛选该组线索；
- 📧 **AI 触达**：每条线索一键生成开发信 / 微信话术 / 电话开场白（语气可选）；
- 🔎 **提取联系方式**：一键抓取线索官网，自动回填电话 / 邮箱；
- 📨 **邮件发送**（🔒 暂未开放）：开发信一键发出；
- ⏰ **待跟进提醒**：自动分「已逾期 / 今天到期 / 即将到期」三组展示；
- 🔐 **登录鉴权**（可选）：多用户账号、管理员/普通用户角色；
- 📤 **一键导出**：CSV / Excel 直接下载。

> 端口与监听地址可用环境变量 `LEADRADAR_PORT`、`LEADRADAR_HOST` 覆盖（默认 `127.0.0.1:8000`）。

## 🚀 一键获客（AI 自动筛选）

用最少的操作把「搜索公司 → AI 判断哪些是真实潜在客户 → 入库并分组」串成一步：

1. 先在「⚙️ 设置」填入 **AI API Key**（`LEADRADAR_LLM_KEY`，默认用 DeepSeek，也支持 OpenAI 兼容接口）与一个搜索源 Key（天眼查 / 高德 / CNBizAPI 任选）。
2. 点左侧「🚀 获客」，填目标行业 + 地域，勾选「🤖 一键获客」；可选填「线索组名称」（留空自动按 `行业·地域·日期` 命名）。
3. 点「开始获客」，后台自动完成：联网搜索 → 去重 → **AI 逐条筛选**（剔除黄页/招聘/新闻/无关行业）→ 存入线索库并打上 `组:<名称>` 标签。
4. 完成后弹窗显示「扫描 N 条 / 去重 M 家 / AI 保留 K 家 / 入库 J 条」，可一键跳转查看该分组。

> 没配 AI Key 时，一键获客会提示先配置；「搜索后端」选 `Agent 模式` 时无法在服务端自动执行，需改为天眼查/高德等可联网后端。AI 筛选失败时会自动“保留全部结果”兜底，不会丢数据。
> 底层接口：`POST /api/auto-mine`，body `{industry, region, company_type, keywords, backend, group_name, num}`，返回 `{group, group_label, backend, queries, scanned, unique, kept, added, skipped, note}`。

## 全部命令

| 命令 | 作用 | 示例 |
| --- | --- | --- |
| `serve` | 启动 Web 管理服务 | `python leadradar.py serve` |
| `add` | 新增一条线索（自动查重） | `python leadradar.py add --company "深圳市XX科技" --industry 智能家居 --region 深圳` |
| `import` | 从 JSON 批量导入 | `python leadradar.py import --file companies.json` |
| `query` | 查询线索（多条件过滤） | `python leadradar.py query --industry 智能家居 --region 深圳 --status new` |
| `update` | 更新状态/联系方式/标签/跟进 | `python leadradar.py update --id abc123 --status contacted --notes "已发邮件"` |
| `delete` | 删除线索 | `python leadradar.py delete --id abc123` |
| `export` | 导出 CSV / Excel | `python leadradar.py export --format xlsx` |
| `stats` | 统计（状态/行业/地域/可信度） | `python leadradar.py stats` |
| `existing` | 列出已有公司名（搜索时跳过） | `python leadradar.py existing --industry 智能家居` |
| `check-dupes` | 查重 | `python leadradar.py check-dupes --company "深圳市XX科技"` |
| `search` | 生成搜索词 / 联网搜索 | `python leadradar.py search --industry 智能家居 --region 深圳` |
| `log-search` | 记录一次搜索 | `python leadradar.py log-search --query "深圳智能家居" --results 12 --new 8` |
| `search-history` | 查看搜索历史 | `python leadradar.py search-history` |
| `follow-ups` | 查看待跟进线索 | `python leadradar.py follow-ups --days 7` |
| `sources` | 查看各搜索源密钥配置状态 | `python leadradar.py sources` |
| `enrich` | 抓取官网提取电话/邮箱 | `python leadradar.py enrich --id abc123` |
| `outreach` | 生成开发信 / 话术 | `python leadradar.py outreach --id abc123 --channel email --tone 专业` |
| `send` | SMTP 发送开发信（🔒 暂未开放） | `python leadradar.py send --id abc123 --tone 专业` |
| `remind` | 查看跟进提醒（可弹桌面通知） | `python leadradar.py remind --notify` |
| `user` | 管理用户（增删/改密/列表） | `python leadradar.py user --add sales --password 123 --role user` |
| `demo` | 导入示例数据 | `python leadradar.py demo` |

## 目录结构

```
leadradar/
├── leadradar.py              # 便捷入口
├── leadlib/                  # 核心库（可 import 复用）
│   ├── cli.py                # 命令行入口（argparse）
│   ├── config.py             # 数据目录 / 端口解析
│   ├── models.py             # 数据模型 / 状态机 / 可信度 / 公司名规范化
│   ├── db.py                 # SQLite 数据库层（建表 / 迁移 / 增删改查）
│   ├── service.py            # 业务服务层（CLI 与 REST API 共用）
│   ├── search.py             # 联网获客搜索（多搜索源：serper/bing/企查查/天眼查/LinkedIn/CNBizAPI/高德地图）
│   ├── outreach.py           # AI 触达（开发信/微信话术/电话开场白，模板 + LLM）
│   ├── enrich.py             # 联系方式提取（抓官网，正则提取电话/邮箱）
│   ├── mailer.py             # SMTP 邮件发送（把开发信真正发出去）
│   ├── notify.py             # 桌面通知（Windows 弹窗）
│   ├── server.py             # REST API + 静态网页服务 + 登录鉴权
│   └── report.py             # 统计 + CSV / Excel 导出
├── web/                      # Web 管理界面（纯 HTML/CSS/JS）
│   ├── index.html
│   ├── style.css
│   └── app.js
├── SKILL.md                  # DSH Agent 技能定义（在 DSH 里当技能用）
├── examples/sample-leads.json # 示例数据
├── tests/test_leadradar.py   # 单元测试
└── pyproject.toml            # 打包配置
```

## REST API

`serve` 启动后，前端与外部程序都通过 REST API 访问线索库（返回 JSON）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查（含鉴权开关状态） |
| POST | `/api/login` | 登录，返回 token（`{username,password}`） |
| POST | `/api/logout` | 登出（使 token 失效） |
| GET | `/api/me` | 当前登录用户 |
| GET | `/api/stats` | 统计概览 |
| GET | `/api/leads?industry=&region=&status=&keyword=&limit=&offset=` | 线索列表（多条件过滤） |
| GET | `/api/leads/{id}` | 单条线索 |
| POST | `/api/leads` | 新增（重复返回 409） |
| PUT | `/api/leads/{id}` | 更新（部分字段） |
| DELETE | `/api/leads/{id}` | 删除 |
| GET | `/api/companies` | 已有公司名（获客时去重） |
| GET | `/api/follow-ups?days=7` | 待跟进线索 |
| GET | `/api/reminders` | 跟进提醒（逾期/今天/未来 三组） |
| GET | `/api/search-history` | 搜索历史 |
| POST | `/api/search` | 生成搜索词 / 联网搜索 |
| POST | `/api/import` | 批量导入 |
| POST | `/api/log-search` | 记录一次搜索 |
| GET | `/api/sources` | 各搜索源密钥配置状态 |
| POST | `/api/outreach` | 生成触达文案（`{id,tone,channel}`） |
| POST | `/api/enrich` | 抓官网提取联系方式（`{id}` 单条 或 `{limit}` 批量） |
| POST | `/api/send` | SMTP 发送开发信（🔒 暂未开放） |
| GET | `/api/users` | 用户列表（管理员） |
| POST | `/api/users` | 添加用户（管理员） |
| DELETE | `/api/users/{username}` | 删除用户（管理员） |
| GET | `/api/export?format=csv\|xlsx` | 导出下载 |

> 鉴权开启时，除 `/api/health`、`/api/login`、`/api/logout` 外都需要在请求头带 `X-Auth-Token: <token>`（或 `Authorization: Bearer <token>`）。

## 数据存哪里

数据以 **SQLite 单文件 `leadradar.db`** 持久化，数据目录优先级（从高到低）：

1. 环境变量 `LEADRADAR_DATA_DIR` —— 显式指定；
2. `DSH_WORKSPACE` / `OPENCLAW_WORKSPACE` 下的 `memory/lead-data/` —— 跑在 DSH 里时自动接入；
3. `~/.dsh/workspace/memory/lead-data/`；
4. 当前目录下 `data/`。

```
<数据目录>/
├── leadradar.db        # SQLite 数据库（线索 + 搜索历史）
└── export/             # 导出的 CSV / Excel
```

> 旧版 `leads.json` 在首次启动时自动迁移进 SQLite，无需手动处理。

## 线索字段

```json
{
  "id": "uuid",
  "company": "公司名称",
  "business": "主营业务",
  "industry": "行业",
  "region": "地域",
  "website": "官网",
  "phone": "电话",
  "email": "邮箱",
  "address": "地址",
  "contacts": [{"name": "姓名", "title": "职位", "phone": "", "email": "", "wechat": "", "linkedin": ""}],
  "sources": [{"name": "企查查", "url": "...", "trusted": true}],
  "credibility": 2,
  "status": "new",
  "tags": ["重点"],
  "follow_up_date": "2026-12-05",
  "created_at": "2026-05-30T17:00:00+08:00",
  "updated_at": "2026-05-30T17:00:00+08:00",
  "notes": ""
}
```

- **状态机**：`new`（新线索）→ `contacted`（已联系）→ `qualified`（已确认意向）→ `won`（成交）/ `lost`（流失），也可 `disqualified`（淘汰）。
- **可信度**：0-3 分，来源交叉验证越多越高。

## 联网搜索后端

`search` 命令（与 Web 界面的「智能获客」）支持八种后端：

| 后端 | 说明 | 需要的环境变量 |
| --- | --- | --- |
| `agent`（默认） | 生成搜索词 + 已有公司清单，由 DSH Agent 用 web_search/web_fetch 完成获客 | 无 |
| `serper` | 调 serper.dev 的 Google 搜索 API | `SERPER_API_KEY` |
| `bing` | 调 Azure Bing Search API | `BING_API_KEY`（可选 `BING_ENDPOINT`） |
| `qcc` | 企查查开放平台工商信息检索（需企业实名认证，个人无法免费接入） | `QCC_API_KEY` + `QCC_SECRET_KEY` |
| `tyc` | 天眼查开放平台企业搜索（个人手机号注册即可，免费约 500 次/天） | `TYC_TOKEN` |
| `linkedin` | LinkedIn 公司主页检索（经 serper/bing 执行 `site:` 搜索） | `SERPER_API_KEY` 或 `BING_API_KEY` |
| `cnbiz` | CNBizAPI 企业工商信息（国家企业信用信息公示系统，个人邮箱注册，免费 200 次/月） | `CNBIZ_API_KEY` |
| `amap` | 高德地图 POI 关键词搜索（个人认证免费 5000 次/月，可返回商户电话） | `AMAP_API_KEY` |

```bash
python leadradar.py search --industry 智能家居 --region 深圳 --backend serper
python leadradar.py sources   # 查看各后端密钥是否已配置
```

## 在 DSH 里当技能用

本项目自带 `SKILL.md`，遵循 **Agent Skills 开放标准**（SKILL.md + YAML frontmatter），可放进 DSH 技能目录后由 Agent 自动执行「联网获客」全流程：

```bash
# 方式一：用户级技能目录
mkdir -p ~/.agents
# 把本目录（leadradar/）复制或软链到 ~/.agents/leadradar

# 方式二：项目级技能目录
cp -r leadradar /path/to/your/project/.agents/
```

放入后，在 DSH 里直接说「用B2B 获客雷达找深圳做智能家居的公司」，Agent 就会按 SKILL.md 的流程搜索、验证、入库。

## 运行测试

```bash
python -m unittest discover -s tests -v
```

## （可选）打包成 Windows .exe

> 📌 本项目以**网页版**为主要形态：直接 `python leadradar.py serve` 用浏览器打开即可，无需打包。以下 exe 打包仅为离线分发时的可选方案。

把项目打成免安装的单文件可执行程序（目标机器无需装 Python）：

```bash
# 1. 安装打包工具（一次性）
python -m pip install pyinstaller openpyxl

# 2. 打包（在 leadradar/ 目录下执行）
python -m PyInstaller --noconfirm --clean --onefile --name leadradar `
  --add-data "web;web" --add-data "examples;examples" `
  --hidden-import leadlib.server --hidden-import leadlib.search `
  --hidden-import openpyxl leadradar.py

# 也可以用已生成的 spec（等价于上面的命令）
# python -m PyInstaller --noconfirm --clean leadradar.spec
```

产物在 `dist/leadradar.exe`（约 9 MB，单文件）：

- **双击 `leadradar.exe`**：直接启动 Web 管理界面并自动打开浏览器（默认 http://127.0.0.1:8000）。
- **命令行用法**：`leadradar.exe serve`、`leadradar.exe stats`、`leadradar.exe add --company ...` 等，与 `python leadradar.py` 完全一致。
- **数据目录**：同样遵循 `LEADRADAR_DATA_DIR` 优先级规则，exe 与代码版共用同一份 SQLite 数据。
- `openpyxl` 已打包进 exe，`export --format xlsx` 可直接导出 Excel，不依赖本机 Python。

> 以后改完代码，重跑第 2 步即可重新生成 exe。

## 环境变量

| 变量 | 作用 | 默认 |
| --- | --- | --- |
| `LEADRADAR_DATA_DIR` | 数据目录 | 见「数据存哪里」 |
| `LEADRADAR_HOST` / `LEADRADAR_PORT` | Web 服务监听地址 / 端口 | `127.0.0.1` / `8000` |
| `LEADRADAR_AUTH` | 开启登录鉴权（`1`/`true`/`yes`/`on`） | 关闭 |
| `LEADRADAR_ADMIN_PASSWORD` | 首次启动时 admin 初始密码 | `admin123` |
| `LEADRADAR_LLM_KEY` | AI 大模型 API Key（OpenAI 兼容）：一键获客自动筛选 + AI 触达 | 无（无则一键获客不可用、触达回退模板） |
| `LEADRADAR_LLM_BASE` / `LEADRADAR_LLM_MODEL` | LLM 接口地址 / 模型 | `https://api.deepseek.com` / `deepseek-chat` |
| `LEADRADAR_REMIND_INTERVAL_MINUTES` | 定时桌面提醒间隔（分钟，0=关闭） | `0` |
| `LEADRADAR_SMTP_HOST` | SMTP 服务器（如 `smtp.qq.com`） | 无（不配置则不能发邮件） |
| `LEADRADAR_SMTP_PORT` | SMTP 端口 | `465` |
| `LEADRADAR_SMTP_USER` / `LEADRADAR_SMTP_PASSWORD` | SMTP 账号 / 授权码 | 无 |
| `LEADRADAR_SMTP_FROM` | 发件人地址 | 等于 USER |
| `LEADRADAR_SMTP_SSL` / `LEADRADAR_SMTP_STARTTLS` | SSL / STARTTLS 开关 | `true` / `false` |
| `SERPER_API_KEY` / `BING_API_KEY` | Serper / Bing 搜索 Key | 无 |
| `QCC_API_KEY` / `QCC_SECRET_KEY` | 企查查开放平台密钥（需企业实名认证） | 无 |
| `TYC_TOKEN` | 天眼查开放平台 Token（个人手机号注册，免费约 500 次/天） | 无 |
| `CNBIZ_API_KEY` | CNBizAPI 企业工商信息 Key（免费 200 次/月） | 无 |
| `AMAP_API_KEY` | 高德地图 Web 服务 Key（个人认证免费 5000 次/月） | 无 |

## 登录鉴权与多用户（可选）

默认关闭，本地单机使用无需登录。开启方式：

```bash
# Windows PowerShell
$env:LEADRADAR_AUTH = "1"
$env:LEADRADAR_ADMIN_PASSWORD = "改成你的初始密码"
python leadradar.py serve
```

首次启动自动创建 `admin` 账号（初始密码见 `LEADRADAR_ADMIN_PASSWORD`，默认 `admin123`），登录后可用 `user` 命令管理：

```bash
python leadradar.py user --list                                  # 列出用户
python leadradar.py user --reset admin --password 新密码           # 修改密码
python leadradar.py user --add sales --password 123 --role user    # 添加普通用户
python leadradar.py user --delete sales                          # 删除用户
```

- `admin`（管理员）：可管理用户；`user`（普通用户）：只能浏览 / 编辑线索。
- 鉴权开启后，所有 `/api/*`（除 `/api/health`、`/api/login`、`/api/logout`）与 Web 界面操作都需要登录，前端会自动弹出登录框。
- 关闭鉴权（不设 `LEADRADAR_AUTH`）即恢复免登录。

## 定时跟进提醒

- Web 界面点「⏰ 待跟进」随时可看；CLI 用 `python leadradar.py remind`。
- **桌面弹窗提醒**：设 `LEADRADAR_REMIND_INTERVAL_MINUTES`（如 `30`）后启动 `serve`，服务会在后台每隔 N 分钟检查一次「已逾期 / 今天到期」的线索并弹窗提示。

## AI 触达（自动写开发信）

每条线索可一键生成触达文案（开发信 / 微信话术 / 电话开场白，语气可选专业 / 简洁 / 热情 / 幽默）：

- **未配置 LLM**：使用内置模板，纯本地零依赖，永远可用；
- **配置了 `LEADRADAR_LLM_KEY`**：调用 OpenAI 兼容接口（默认 DeepSeek）生成更个性化的文案，失败时自动回退模板。

```bash
python leadradar.py outreach --id abc123 --tone 专业 --channel email
```

## 联系方式提取（抓官网）

线索有了官网地址后，可一键抓取官网首页提取公开的电话 / 邮箱并回填：

```bash
python leadradar.py enrich --id abc123     # 单条（ID 可只填前几位）
python leadradar.py enrich                 # 批量（抓取所有「有官网但缺电话/邮箱」的线索）
```

- Web 界面每条线索的「🔎」按钮同效；点击后自动回填到该线索。
- 仅抓取**公开网页**（首页 HTML 前 2MB），正则识别手机 / 座机 / 400 / 邮箱，自动去重、过滤图片与占位符，最多各回填 5 个。

## 邮件发送（SMTP）🔒 暂未开放

> ⚠️ 发信功能当前**暂时关闭**（SMTP 接口与配置已预留，后续版本开放）。当前可用 `outreach` 生成文案后手动复制发送。

配置 SMTP 后，生成的开发信可以**真正发出去**：

```bash
python leadradar.py send --id abc123 --tone 专业          # 发送到线索邮箱（第一个）
python leadradar.py send --id abc123 --to ceo@x.com       # 指定收件人
```

- Web 界面「触达文案」弹窗里，渠道选「开发信邮件」时会出现收件邮箱框 + 「🔒 发信暂未开放」按钮。
- 未配置 SMTP 时调用会明确报错；收件邮箱优先用 `--to`，缺省取线索 `email` 字段第一个。

## 后续可扩展方向（欢迎往里加内容）

- **批量导入格式**：支持 CSV / Excel 直接导入；
- **跟进时间线**：给每条线索记录完整的沟通历史。

## 🖼️ 界面预览

<div align="center">
  <img src="docs/screenshots/01-list.jpg" width="31%" alt="线索列表" />
  <img src="docs/screenshots/02-find.jpg" width="31%" alt="智能获客" />
  <img src="docs/screenshots/03-add.jpg" width="31%" alt="新增线索" />
  <img src="docs/screenshots/04-followups.jpg" width="31%" alt="跟进" />
  <img src="docs/screenshots/05-pitch.jpg" width="31%" alt="AI 触达" />
  <img src="docs/screenshots/06-settings.jpg" width="31%" alt="设置" />
  <img src="docs/screenshots/07-about.jpg" width="31%" alt="关于" />
</div>

## ⚠️ 合规提示

只搜索公开信息，不越权爬取付费内容；自动化联系客户时请遵守相关平台协议与《个人信息保护法》等法规。
