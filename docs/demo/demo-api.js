/* ============================================================
   B2B 获客雷达 · 纯前端演示模式（GitHub Pages 静态演示）
   ------------------------------------------------------------
   本文件只在 docs/demo/ 页面加载；正式应用（web/）不加载。
   它把 app.js 里的 API 调用重定向到内存假数据，因此所有界面
   （线索列表、搜索、一键获客、编辑、导出、提醒等）都能点。
   ============================================================ */
window.DEMO_MODE = true;

(function () {
  "use strict";

  // ---------- 小工具 ----------
  const pad = (n) => String(n).padStart(2, "0");
  const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const isoTime = (d) =>
    `${isoDate(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}+08:00`;
  const shiftDays = (n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    return d;
  };
  const todayStr = () => isoDate(new Date());

  let seq = 1;
  const uid = () => "demo-lead-" + String(seq++).padStart(3, "0");

  const now = new Date();
  const mkTime = (daysAgo) => {
    const d = new Date(now.getTime() - daysAgo * 86400000);
    return isoTime(d);
  };

  // ---------- 示例线索 ----------
  const leads = [
    {
      id: "demo-lead-001",
      company: "苏州德邦博雅智能家具有限公司",
      business: "公司企业;公司;公司",
      industry: "智能家居",
      region: "苏州市",
      website: "",
      phone: "18913560588",
      email: "",
      address: "黎里镇黎民北路828号",
      credibility: 1,
      status: "new",
      tags: ["amap", "组:智能家居·苏州·2026-12-05"],
      follow_up_date: "",
      notes: "来自「amap」搜索",
      created_at: mkTime(3),
      updated_at: mkTime(3),
      contacts: [],
      sources: [{ name: "高德地图", url: "", trusted: true }],
    },
    {
      id: "demo-lead-002",
      company: "深圳市智联科技有限公司",
      business: "智能硬件;物联网解决方案;软件开发",
      industry: "科技",
      region: "深圳市",
      website: "https://www.zhilian-tech.com",
      phone: "0755-88886666",
      email: "sales@zhilian-tech.com",
      address: "深圳市南山区科技园南区科技大厦18楼",
      credibility: 3,
      status: "contacted",
      tags: ["serper", "组:科技·深圳·2026-12-04"],
      follow_up_date: isoDate(shiftDays(0)),
      notes: "已发送第一封开发信，等待回复",
      created_at: mkTime(5),
      updated_at: mkTime(1),
      contacts: [
        { name: "李明", title: "采购总监", phone: "13800138001", email: "liming@zhilian-tech.com", wechat: "liming888", linkedin: "" },
      ],
      sources: [
        { name: "Serper", url: "https://www.zhilian-tech.com", trusted: true },
        { name: "企业官网", url: "https://www.zhilian-tech.com/about", trusted: true },
      ],
    },
    {
      id: "demo-lead-003",
      company: "杭州云帆网络科技有限公司",
      business: "SaaS;企业服务;云平台",
      industry: "互联网",
      region: "杭州市",
      website: "https://www.yunfan.com.cn",
      phone: "0571-87654321",
      email: "contact@yunfan.com.cn",
      address: "杭州市余杭区文一西路969号",
      credibility: 2,
      status: "qualified",
      tags: ["cnbiz", "组:互联网·杭州·2026-12-03"],
      follow_up_date: isoDate(shiftDays(-2)),
      notes: "已电话沟通，对解决方案感兴趣",
      created_at: mkTime(8),
      updated_at: mkTime(2),
      contacts: [
        { name: "王磊", title: "IT经理", phone: "13900139002", email: "wanglei@yunfan.com.cn", wechat: "", linkedin: "" },
      ],
      sources: [{ name: "CNBizAPI", url: "", trusted: true }],
    },
    {
      id: "demo-lead-004",
      company: "上海匠造智能装备有限公司",
      business: "高端装备;工业机器人;自动化",
      industry: "高端制造",
      region: "上海市",
      website: "https://www.jiangzao.com",
      phone: "021-65432100",
      email: "",
      address: "上海市闵行区莘庄工业区申富路8号",
      credibility: 2,
      status: "won",
      tags: ["amap", "组:高端制造·上海·2026-12-01"],
      follow_up_date: "",
      notes: "已签约，首期项目交付中",
      created_at: mkTime(12),
      updated_at: mkTime(4),
      contacts: [
        { name: "赵军", title: "生产总监", phone: "13700137003", email: "", wechat: "", linkedin: "" },
      ],
      sources: [{ name: "高德地图", url: "", trusted: true }],
    },
    {
      id: "demo-lead-005",
      company: "苏州云启软件有限公司",
      business: "软件外包;ERP;小程序开发",
      industry: "软件",
      region: "苏州市",
      website: "https://www.yunqi-soft.cn",
      phone: "0512-66668888",
      email: "bd@yunqi-soft.cn",
      address: "苏州市工业园区星湖街328号",
      credibility: 3,
      status: "qualified",
      tags: ["serper", "组:智能家居·苏州·2026-12-05"],
      follow_up_date: isoDate(shiftDays(12)),
      notes: "需求明确，报价中",
      created_at: mkTime(6),
      updated_at: mkTime(2),
      contacts: [
        { name: "陈晓", title: "商务负责人", phone: "13600136004", email: "chenxiao@yunqi-soft.cn", wechat: "chenxiao_wx", linkedin: "" },
      ],
      sources: [{ name: "Serper", url: "https://www.yunqi-soft.cn", trusted: true }],
    },
    {
      id: "demo-lead-006",
      company: "南京弘远新能源科技有限公司",
      business: "储能;光伏;新能源集成",
      industry: "新能源",
      region: "南京市",
      website: "https://www.hongyuan-energy.com",
      phone: "025-88889999",
      email: "info@hongyuan-energy.com",
      address: "南京市江宁区秣周东路12号",
      credibility: 2,
      status: "new",
      tags: ["tyc", "组:新能源·南京·2026-12-02"],
      follow_up_date: isoDate(shiftDays(20)),
      notes: "来自天眼查企业搜索",
      created_at: mkTime(9),
      updated_at: mkTime(9),
      contacts: [],
      sources: [{ name: "天眼查", url: "", trusted: true }],
    },
    {
      id: "demo-lead-007",
      company: "苏州博雅智能家居有限公司",
      business: "智能家居;全屋定制",
      industry: "智能家居",
      region: "苏州市",
      website: "",
      phone: "0512-12345678",
      email: "",
      address: "苏州市相城区元和街道阳澄湖西路1288号",
      credibility: 1,
      status: "contacted",
      tags: ["amap", "组:智能家居·苏州·2026-12-05"],
      follow_up_date: "",
      notes: "来自「amap」搜索",
      created_at: mkTime(4),
      updated_at: mkTime(4),
      contacts: [],
      sources: [{ name: "高德地图", url: "", trusted: true }],
    },
    {
      id: "demo-lead-008",
      company: "广州梵星贸易有限公司",
      business: "跨境电商;日用品批发",
      industry: "贸易",
      region: "广州市",
      website: "",
      phone: "020-33334444",
      email: "hello@fanxing-trade.com",
      address: "广州市白云区机场路1630号",
      credibility: 0,
      status: "disqualified",
      tags: ["cnbiz"],
      follow_up_date: "",
      notes: "规模不匹配，已排除",
      created_at: mkTime(15),
      updated_at: mkTime(10),
      contacts: [],
      sources: [],
    },
  ];

  let users = [{ id: 1, username: "演示用户", role: "admin", created_at: mkTime(30) }];
  let searchHistory = [
    { id: 1, query: "智能家居 苏州 生产商 企业名录", results_count: 12, new_leads: 6, industry: "智能家居", region: "苏州", created_at: mkTime(4) },
    { id: 2, query: "科技 深圳 公司 官网", results_count: 18, new_leads: 9, industry: "科技", region: "深圳", created_at: mkTime(5) },
  ];

  const settings = {
    tyc_configured: true,
    tyc_masked: "demo****",
    amap_configured: true,
    amap_masked: "demo****",
    serper_configured: false,
    serper_masked: "",
    ai_configured: true,
    ai_masked: "sk-d****",
    ai_base: "https://api.deepseek.com",
    ai_model: "deepseek-chat",
    demo: true,
  };

  // ---------- 数据计算 ----------
  function computeStats() {
    const status = {}, industry = {}, region = {}, credibility = {};
    let phone = 0, email = 0, contact = 0, follow = 0;
    leads.forEach((l) => {
      status[l.status] = (status[l.status] || 0) + 1;
      if (l.industry) industry[l.industry] = (industry[l.industry] || 0) + 1;
      if (l.region) region[l.region] = (region[l.region] || 0) + 1;
      credibility[String(l.credibility)] = (credibility[String(l.credibility)] || 0) + 1;
      if (l.phone) phone++;
      if (l.email) email++;
      if ((l.contacts || []).length) contact++;
      if (l.follow_up_date) follow++;
    });
    return {
      total: leads.length, status, industry, region, credibility,
      has_phone: phone, has_email: email, has_contact: contact, has_follow_up: follow,
    };
  }

  function keywordMatch(l, kw) {
    if (!kw) return true;
    const k = kw.toLowerCase();
    const hay = [
      l.company, l.business, l.industry, l.region, l.notes,
      (l.tags || []).join(" "),
      (l.contacts || []).map((c) => `${c.name} ${c.title} ${c.phone} ${c.email}`).join(" "),
    ].join(" ").toLowerCase();
    return hay.includes(k);
  }

  function listLeads(q) {
    const industry = q.get("industry") || "";
    const region = q.get("region") || "";
    const status = q.get("status") || "";
    const keyword = q.get("keyword") || "";
    const limit = parseInt(q.get("limit") || "50", 10);
    const offset = parseInt(q.get("offset") || "0", 10);
    const filtered = leads.filter((l) =>
      (!industry || l.industry === industry) &&
      (!region || l.region === region) &&
      (!status || l.status === status) &&
      keywordMatch(l, keyword)
    );
    return { total: filtered.length, leads: filtered.slice(offset, offset + limit) };
  }

  function companies() {
    return leads.map((l) => ({ id: l.id, company: l.company, industry: l.industry, region: l.region, status: l.status }));
  }

  function reminders() {
    const today = todayStr();
    const overdue = [], todayList = [], upcoming = [];
    leads.forEach((l) => {
      if (!l.follow_up_date) return;
      const item = { lead: l, date: l.follow_up_date };
      if (l.follow_up_date < today) overdue.push(item);
      else if (l.follow_up_date === today) todayList.push(item);
      else upcoming.push(item);
    });
    return { overdue, today: todayList, upcoming };
  }

  function sources() {
    return [
      { name: "agent", label: "Agent 模式（由 AI 执行）", configured: true, envs: [], missing: [] },
      { name: "serper", label: "Serper (Google)", configured: false, envs: ["SERPER_API_KEY"], missing: ["SERPER_API_KEY"] },
      { name: "bing", label: "Bing", configured: false, envs: ["BING_API_KEY"], missing: ["BING_API_KEY"] },
      { name: "qcc", label: "企查查", configured: false, envs: ["QCC_KEY"], missing: ["QCC_KEY"] },
      { name: "tyc", label: "天眼查", configured: true, envs: ["TYC_TOKEN"], missing: [] },
      { name: "linkedin", label: "LinkedIn 公司主页", configured: false, envs: [], missing: [] },
      { name: "cnbiz", label: "CNBizAPI 企业工商信息（免费200次/月）", configured: false, envs: ["CNBIZ_API_KEY"], missing: ["CNBIZ_API_KEY"] },
      { name: "amap", label: "高德地图 POI（含电话，免费5000次/月）", configured: true, envs: ["AMAP_API_KEY"], missing: [] },
    ];
  }

  // ---------- 演示结果 ----------
  function demoResults(industry, region) {
    const co = [
      { company: `${region}启明${industry}有限公司`, phone: "0" + (500 + Math.floor(Math.random() * 400)) + "-" + (10000000 + Math.floor(Math.random() * 8999999)), address: `${region}市高新区创新大道${100 + Math.floor(Math.random() * 800)}号`, business: `${industry};技术研发;生产制造` },
      { company: `${region}盛达${industry}科技有限公司`, phone: "", address: `${region}市经济开发区科技路${20 + Math.floor(Math.random() * 80)}号`, business: `${industry};企业服务;供应链`, website: `https://www.demo-${Math.floor(Math.random() * 900 + 100)}.com` },
      { company: `${region}恒通${industry}实业有限公司`, phone: "", address: `${region}市工业园兴业路${8 + Math.floor(Math.random() * 60)}号`, business: `${industry};批发零售;进出口`, website: "" },
    ];
    const out = {};
    out[`${region} ${industry} 企业名录`] = co.slice(0, 2).map((c, i) => ({ title: c.company, company: c.company, phone: c.phone, address: c.address, business: c.business, url: c.website || "", snippet: c.address + (c.phone ? " · " + c.phone : "") }));
    out[`${region} ${industry} 公司 官网`] = [co[2]].map((c) => ({ title: c.company, company: c.company, phone: c.phone, address: c.address, business: c.business, url: c.website || "", snippet: c.address + (c.phone ? " · " + c.phone : "") }));
    return out;
  }

  function newLeadFromBody(body) {
    const t = nowTime();
    const lead = {
      id: uid(),
      company: (body.company || "").trim(),
      business: (body.business || "").trim(),
      industry: (body.industry || "").trim(),
      region: (body.region || "").trim(),
      website: (body.website || "").trim(),
      phone: (body.phone || "").trim(),
      email: (body.email || "").trim(),
      address: (body.address || "").trim(),
      credibility: typeof body.credibility === "number" ? body.credibility : 0,
      status: body.status || "new",
      tags: Array.isArray(body.tags) ? body.tags : [],
      follow_up_date: body.follow_up_date || "",
      notes: body.notes || "",
      created_at: t,
      updated_at: t,
      contacts: Array.isArray(body.contacts) ? body.contacts : [],
      sources: Array.isArray(body.sources) ? body.sources : [],
    };
    return lead;
  }

  function nowTime() { return isoTime(new Date()); }

  function applyUpdate(lead, body) {
    ["company", "business", "industry", "region", "website", "phone", "email", "address", "status", "follow_up_date", "notes"].forEach((k) => {
      if (body[k] !== undefined) lead[k] = body[k];
    });
    if (body.tags !== undefined) lead.tags = body.tags;
    if (body.contacts !== undefined) lead.contacts = body.contacts;
    if (body.sources !== undefined) lead.sources = body.sources;
    if (body.credibility !== undefined) lead.credibility = body.credibility;
    lead.updated_at = nowTime();
    return lead;
  }

  function json(obj) {
    // 模拟异步网络
    return new Promise((resolve) => setTimeout(() => resolve(obj), 120));
  }

  // ---------- 路由 ----------
  window.demoApi = async function (path, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const [rawPath, rawQuery] = path.split("?");
    const q = new URLSearchParams(rawQuery || "");
    const body = opts.body ? JSON.parse(opts.body) : {};

    // 登录相关：演示模式下永远已登录
    if (rawPath === "/api/login") return json({ token: "demo-token", username: "演示用户", role: "admin" });
    if (rawPath === "/api/logout") return json({ ok: true });
    if (rawPath === "/api/me") return json({ username: "演示用户", role: "admin", auth: true });
    if (rawPath === "/api/health") return json({ status: "ok", version: "0.4.0-demo", db: "memory", auth: true });

    if (rawPath === "/api/stats" && method === "GET") return json(computeStats());
    if (rawPath === "/api/settings" && method === "GET") return json(settings);
    if (rawPath === "/api/settings" && method === "POST") {
      Object.assign(settings, { demo: true });
      if (body.tyc_token) { settings.tyc_configured = true; settings.tyc_masked = "demo****"; }
      if (body.amap_key) { settings.amap_configured = true; settings.amap_masked = "demo****"; }
      if (body.serper_key) { settings.serper_configured = true; settings.serper_masked = "demo****"; }
      if (body.ai_key) { settings.ai_configured = true; settings.ai_masked = "sk-d****"; }
      if (body.ai_base) settings.ai_base = body.ai_base;
      if (body.ai_model) settings.ai_model = body.ai_model;
      return json({ ok: true, saved: Object.keys(body).filter((k) => body[k]) });
    }
    if (rawPath === "/api/sources" && method === "GET") return json({ sources: sources() });
    if (rawPath === "/api/reminders" && method === "GET") return json(reminders());
    if (rawPath === "/api/companies" && method === "GET") return json({ companies: companies() });
    if (rawPath === "/api/search-history" && method === "GET") return json({ items: searchHistory });
    if (rawPath.startsWith("/api/users")) {
      if (method === "GET") return json({ users });
      if (method === "POST") {
        if (users.some((u) => u.username === body.username)) throw new Error("用户已存在");
        users.push({ id: users.length + 1, username: body.username, role: body.role || "user", created_at: nowTime() });
        return json({ username: body.username, role: body.role || "user" });
      }
      if (method === "DELETE") {
        const name = decodeURIComponent(rawPath.split("/").pop());
        users = users.filter((u) => u.username !== name);
        return json({ deleted: true });
      }
    }

    if (rawPath === "/api/leads" && method === "GET") return json(listLeads(q));
    if (rawPath === "/api/leads" && method === "POST") {
      const lead = newLeadFromBody(body);
      if (!lead.company) throw new Error("公司名称不能为空");
      leads.unshift(lead);
      return json(lead);
    }
    if (rawPath.startsWith("/api/leads/")) {
      const id = rawPath.split("/").pop();
      const lead = leads.find((l) => l.id === id);
      if (!lead) throw new Error("线索不存在");
      if (method === "GET") return json(lead);
      if (method === "PUT") return json(applyUpdate(lead, body));
      if (method === "DELETE") {
        const i = leads.indexOf(lead);
        leads.splice(i, 1);
        return json({ deleted: true });
      }
    }

    if (rawPath === "/api/import" && method === "POST") {
      const items = body.leads || [];
      let added = 0;
      items.forEach((it) => {
        if (!it || !it.company) return;
        const dup = leads.some((l) => l.company.replace(/\s/g, "") === it.company.replace(/\s/g, ""));
        if (dup) return;
        leads.unshift(newLeadFromBody(it));
        added++;
      });
      return json({ added, total: leads.length });
    }

    if (rawPath === "/api/enrich" && method === "POST") {
      const lead = leads.find((l) => l.id === body.id || l.id.startsWith(body.id || "___"));
      if (!lead) throw new Error("线索不存在");
      const found = { phones: lead.phone ? [] : ["0512-6666" + Math.floor(1000 + Math.random() * 9000)], emails: lead.email ? [] : [`bd@${(lead.company || "demo").slice(0, 4)}.com`] };
      if (found.phones.length) lead.phone = found.phones[0];
      if (found.emails.length) lead.email = found.emails[0];
      if (found.phones.length || found.emails.length) {
        lead.sources = (lead.sources || []).concat([{ name: "官网抓取（演示）", url: lead.website || "", trusted: true }]);
      }
      lead.updated_at = nowTime();
      return json({ lead, found, error: null });
    }

    if (rawPath === "/api/search" && method === "POST") {
      const industry = body.industry || "";
      const region = body.region || "";
      const queries = [
        `${region} ${industry} 企业名录`,
        `${region} ${industry} 公司 官网`,
        `${region} ${industry} 供应商 厂家`,
        `${region} ${industry} 公司 电话 联系方式`,
      ];
      return json({
        queries,
        existing: leads.map((l) => l.company),
        results: demoResults(industry, region),
      });
    }

    if (rawPath === "/api/auto-mine" && method === "POST") {
      const industry = body.industry || "";
      const region = body.region || "";
      const groupName = body.group_name || `${industry}·${region}·${todayStr()}`;
      const groupTag = "组:" + groupName;
      const results = demoResults(industry, region);
      const flat = [];
      Object.values(results).forEach((arr) => arr.forEach((r) => flat.push(r)));
      const unique = [];
      const seen = new Set();
      flat.forEach((r) => {
        const key = (r.company || "").replace(/\s/g, "");
        if (key && !seen.has(key)) { seen.add(key); unique.push(r); }
      });
      let added = 0, skipped = 0;
      unique.slice(0, 5).forEach((r) => {
        const dup = leads.some((l) => l.company.replace(/\s/g, "") === (r.company || "").replace(/\s/g, ""));
        if (dup) { skipped++; return; }
        leads.unshift(newLeadFromBody({
          company: r.company, phone: r.phone || "", email: "", address: r.address || "",
          website: r.url || "", business: r.business || "", industry, region,
          tags: ["amap", groupTag], notes: "来自「amap」搜索（演示）",
          sources: [{ name: "高德地图（演示）", url: "", trusted: true }],
        }));
        added++;
      });
      return json({
        group: groupTag, group_label: groupName, backend: (body.backends || ["amap"]).join("+"),
        queries: ["演示查询"], scanned: flat.length, unique: unique.length,
        kept: Math.min(unique.length, 5), added, skipped,
        note: "演示模式：结果与 AI 筛选为模拟数据",
      });
    }

    if (rawPath === "/api/outreach" && method === "POST") {
      const lead = leads.find((l) => l.id === body.id) || { company: "贵公司" };
      const channel = body.channel || "email";
      if (channel === "email") {
        return json({
          subject: `关于${lead.company}业务合作的初步沟通`,
          body: `${lead.company} 您好：\n\n我们关注到贵公司在行业内的业务布局，希望就相关合作与您进一步交流。\n\n我们可提供：\n1. 定制化解决方案与技术支持；\n2. 灵活的商务合作模式；\n3. 快速响应的售前与交付团队。\n\n如方便，期待与您约 15 分钟电话沟通。\n\n顺祝商祺！\n（演示文案）`,
        });
      }
      if (channel === "wechat") {
        return json({ title: "微信打招呼", content: `${lead.company} 您好，我是……，看到贵公司业务与我们有契合点，想简单交流一下合作可能，方便加个微信吗？（演示文案）` });
      }
      return json({ title: "电话开场白", content: `您好，请问是${lead.company}吗？我是……，关于……想占用您两分钟时间，方便吗？（演示文案）` });
    }

    if (rawPath === "/api/log-search" && method === "POST") {
      searchHistory.unshift({
        id: searchHistory.length + 1, query: body.query || "演示查询",
        results_count: body.results || 0, new_leads: body.new_leads || 0,
        industry: body.industry || "", region: body.region || "", created_at: nowTime(),
      });
      return json({ ok: true });
    }

    // 兜底
    throw new Error("演示模式未实现该接口：" + rawPath);
  };

  // ---------- 导出（演示版导出 CSV） ----------
  window.demoExport = function (fmt) {
    if (fmt === "xlsx") {
      alert("在线演示版暂只支持导出 CSV；Excel 导出请使用本地版。");
      return;
    }
    const rows = [["公司", "行业", "地域", "电话", "邮箱", "状态", "标签", "地址"]];
    leads.forEach((l) => rows.push([l.company, l.industry, l.region, l.phone, l.email, l.status, (l.tags || []).join(" | "), l.address]));
    const csv = rows.map((r) => r.map((v) => `"${String(v || "").replace(/"/g, '""')}"`).join(",")).join("\r\n");
    const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "leads-demo.csv";
    a.click();
    URL.revokeObjectURL(url);
  };
})();
