/* B2B 获客雷达 · 前端应用（对接 leadlib/server.py 的 REST API） */
(() => {
  "use strict";

  const API = "";
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => document.querySelectorAll(sel);

  // ---- 全局状态 ----
  const state = {
    page: 0,
    limit: 20,
    total: 0,
    editingId: null,
    token: localStorage.getItem("lr_token") || "",
    me: null,
    settings: null,
    pitchLead: null,
    mineResults: [],
    mineCategory: "",
    mineHeader: "",
    mineIndustry: "",
    mineRegion: "",
    mineBackend: "agent",
    mineSources: null,
    statusLabels: {
      new: "🆕 新线索", contacted: "📨 已联系", qualified: "✅ 已确认",
      disqualified: "🚫 已排除", won: "🏆 已成交", lost: "❌ 已流失",
    },
  };

  // ---- 工具 ----
  async function api(path, opts = {}) {
    if (window.DEMO_MODE && typeof window.demoApi === "function") {
      return window.demoApi(path, opts);
    }
    const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
    if (state.token) headers["X-Auth-Token"] = state.token;
    const res = await fetch(API + path, { ...opts, headers });
    const ct = res.headers.get("Content-Type") || "";
    if (ct.includes("application/json")) {
      const data = await res.json();
      if (!res.ok) {
        if (res.status === 401 && !path.startsWith("/api/login")) showLogin();
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      return data;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res;
  }

  function toast(msg, err = false) {
    const t = $("#toast");
    t.textContent = msg;
    t.className = "toast show" + (err ? " err" : "");
    setTimeout(() => (t.className = "toast"), 2600);
  }

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function debounce(fn, ms) {
    let t;
    return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
  }

  // ---- 弹窗 ----
  function openModal(el) { el.hidden = false; }
  function closeModal(el) { el.hidden = true; }
  $$("[data-close]").forEach((b) => b.addEventListener("click", () => {
    closeModal(b.closest(".modal"));
  }));
  $$(".modal").forEach((m) => m.addEventListener("click", (e) => {
    if (e.target === m) closeModal(m);
  }));

  // ---- 统计 ----
  async function loadStats() {
    const s = await api("/api/stats");
    const cards = [
      { label: "线索总数", num: s.total, cls: "blue", filter: "" },
      { label: "已确认", num: s.status?.qualified || 0, cls: "green", filter: "qualified" },
      { label: "待跟进", num: s.has_follow_up || 0, cls: "amber", filter: "" },
      { label: "已成交", num: s.status?.won || 0, cls: "", filter: "won" },
      { label: "有电话", num: s.has_phone || 0, cls: "", filter: "" },
      { label: "有邮箱", num: s.has_email || 0, cls: "", filter: "" },
    ];
    $("#stats").innerHTML = cards.map((c) => `
      <div class="stat-card" data-filter="${c.filter}">
        <div class="num ${c.cls}">${c.num}</div>
        <div class="label">${c.label}</div>
      </div>`).join("");
    $$(".stat-card").forEach((c) => c.addEventListener("click", () => {
      const f = c.dataset.filter;
      if (f) { $("#fStatus").value = f; state.page = 0; loadLeads(); }
    }));
    $("#followupBadge").textContent = s.has_follow_up || 0;
  }

  // ---- 线索列表 ----
  function currentFilters() {
    const q = new URLSearchParams();
    const add = (k, v) => { if (v) q.set(k, v); };
    add("industry", $("#fIndustry").value);
    add("region", $("#fRegion").value);
    add("status", $("#fStatus").value);
    add("keyword", $("#q").value.trim());
    q.set("limit", state.limit);
    q.set("offset", state.page * state.limit);
    return q;
  }

  function renderRow(l) {
    const contacts = (l.contacts || []).slice(0, 3).map((c) => {
      const bits = [];
      if (c.name) bits.push(esc(c.name) + (c.title ? ` (${esc(c.title)})` : ""));
      if (c.phone) bits.push(`<a href="tel:${esc(c.phone)}" title="${esc(c.phone)}">📞</a>`);
      if (c.email) bits.push(`<a href="mailto:${esc(c.email)}" title="${esc(c.email)}">✉️</a>`);
      if (c.wechat) bits.push(`💬${esc(c.wechat)}`);
      return bits.join(" ");
    }).filter(Boolean).join(" · ");
    const phone = l.phone ? `<a href="tel:${esc(l.phone)}" title="${esc(l.phone)}">📞 ${esc(l.phone)}</a>` : "";
    const email = l.email ? `<a href="mailto:${esc(l.email)}" title="${esc(l.email)}">✉️ ${esc(l.email)}</a>` : "";
    const contactLine = [phone, email].filter(Boolean).join(" ");
    const groupTags = (l.tags || []).filter((t) => t.startsWith("组:"));
    const normalTags = (l.tags || []).filter((t) => !t.startsWith("组:"));
    const groupChips = groupTags.map((t) => `<span class="tag tag-group" title="线索组">🗂️ ${esc(t.replace(/^组:/, ""))}</span>`).join("");
    const tags = normalTags.map((t) => `<span class="tag">#${esc(t)}</span>`).join("");
    const fu = l.follow_up_date ? `<span class="chip" title="跟进日期">⏰ ${esc(l.follow_up_date)}</span>` : "";
    const biz = l.business ? `<div class="company-biz">${esc(l.business)}</div>` : "";
    const meta = [
      l.industry ? `<span class="chip">${esc(l.industry)}</span>` : "",
      l.region ? `<span class="chip">${esc(l.region)}</span>` : "",
    ].filter(Boolean).join("");
    const statusOpts = Object.entries(state.statusLabels).map(([k, v]) =>
      `<option value="${k}" ${k === l.status ? "selected" : ""}>${v}</option>`).join("");
    const contactHtml = (contactLine || contacts)
      ? `<div class="lc-contact">${contactLine}${contactLine && contacts ? "　" : ""}${contacts}</div>`
      : "";

    return `<article class="lead-card st-${esc(l.status)}">
      <div class="lc-top">
        <div class="lc-name company-name" data-id="${esc(l.id)}" title="点击查看 / 编辑">${esc(l.company)}</div>
      </div>
      ${biz}
      <div class="lc-meta">${meta}${groupChips}${tags}${fu}</div>
      ${contactHtml}
      <div class="lc-foot">
        <select class="status-select st-${esc(l.status)}" data-id="${esc(l.id)}">${statusOpts}</select>
        <div class="row-actions">
          <button class="icon-btn" data-act="enrich" data-id="${esc(l.id)}" title="抓取官网提取电话/邮箱">🔎</button>
          <button class="icon-btn" data-act="pitch" data-id="${esc(l.id)}" title="触达文案">📧</button>
          <button class="icon-btn" data-act="edit" data-id="${esc(l.id)}" title="编辑">✏️</button>
          <button class="icon-btn del" data-act="del" data-id="${esc(l.id)}" title="删除">🗑️</button>
        </div>
      </div>
    </article>`;
  }

  async function loadLeads() {
    const rows = $("#leadRows");
    rows.innerHTML = `<div class="empty">加载中…</div>`;
    try {
      const data = await api("/api/leads?" + currentFilters().toString());
      state.total = data.total;
      const badge = $("#totalBadge");
      if (badge) badge.textContent = data.total;
      if (!data.leads.length) {
        rows.innerHTML = `<div class="empty">暂无线索，点击左侧「＋ 新增」或「🚀 获客」开始</div>`;
      } else {
        rows.innerHTML = data.leads.map(renderRow).join("");
      }
      $("#pageInfo").textContent =
        `共 ${data.total} 条 · 第 ${state.page + 1} / ${Math.max(1, Math.ceil(data.total / state.limit))} 页`;
    } catch (e) {
      rows.innerHTML = `<div class="empty">加载失败：${esc(e.message)}</div>`;
    }
  }

  // ---- 筛选下拉 ----
  async function loadFacets() {
    const data = await api("/api/companies");
    const industries = new Set();
    const regions = new Set();
    data.companies.forEach((c) => {
      if (c.industry) industries.add(c.industry);
      if (c.region) regions.add(c.region);
    });
    const inds = [...industries].sort();
    const regs = [...regions].sort();
    $("#fIndustry").innerHTML = '<option value="">全部行业</option>' +
      inds.map((i) => `<option>${esc(i)}</option>`).join("");
    $("#fRegion").innerHTML = '<option value="">全部地域</option>' +
      regs.map((i) => `<option>${esc(i)}</option>`).join("");
    $("#industryList").innerHTML = inds.map((i) => `<option value="${esc(i)}">`).join("");
  }

  // ---- 新增/编辑 ----
  function openLeadModal(lead) {
    state.editingId = lead ? lead.id : null;
    $("#leadModalTitle").textContent = lead ? `编辑：${lead.company}` : "新增线索";
    const set = (id, v) => { $(id).value = v ?? ""; };
    set("#f_company", lead?.company);
    set("#f_business", lead?.business);
    set("#f_industry", lead?.industry);
    set("#f_region", lead?.region);
    set("#f_website", lead?.website);
    set("#f_phone", lead?.phone);
    set("#f_email", lead?.email);
    set("#f_address", lead?.address);
    set("#f_follow_up", lead?.follow_up_date);
    set("#f_tags", (lead?.tags || []).join(", "));
    set("#f_notes", lead?.notes);
    renderContacts(lead?.contacts || []);
    openModal($("#leadModal"));
  }

  function renderContacts(contacts) {
    const el = $("#contactList");
    if (!contacts.length) contacts = [{ name: "", title: "", phone: "", email: "", wechat: "", linkedin: "" }];
    el.innerHTML = contacts.map((c) => `
      <div class="grid" style="margin-bottom:8px">
        <input class="input" data-c="name" placeholder="姓名" value="${esc(c.name || "")}">
        <input class="input" data-c="title" placeholder="职位" value="${esc(c.title || "")}">
        <input class="input" data-c="phone" placeholder="电话" value="${esc(c.phone || "")}">
        <input class="input" data-c="email" placeholder="邮箱" value="${esc(c.email || "")}">
        <input class="input" data-c="wechat" placeholder="微信" value="${esc(c.wechat || "")}">
        <input class="input" data-c="linkedin" placeholder="LinkedIn" value="${esc(c.linkedin || "")}">
      </div>`).join("");
  }

  function collectContacts() {
    const out = [];
    $$("#contactList .grid").forEach((g) => {
      const c = {};
      g.querySelectorAll("[data-c]").forEach((i) => { c[i.dataset.c] = i.value.trim(); });
      if (c.name || c.phone || c.email) out.push(c);
    });
    return out;
  }

  async function saveLead() {
    const company = $("#f_company").value.trim();
    if (!company) { toast("公司名称不能为空", true); return; }
    const tags = $("#f_tags").value.split(/[,，]/).map((s) => s.trim()).filter(Boolean);
    const payload = {
      company, business: $("#f_business").value.trim(), industry: $("#f_industry").value.trim(),
      region: $("#f_region").value.trim(), website: $("#f_website").value.trim(),
      phone: $("#f_phone").value.trim(), email: $("#f_email").value.trim(),
      address: $("#f_address").value.trim(),
      follow_up_date: $("#f_follow_up").value || null, tags,
      notes: $("#f_notes").value.trim(), contacts: collectContacts(),
    };
    try {
      if (state.editingId) {
        await api(`/api/leads/${state.editingId}`, { method: "PUT", body: JSON.stringify(payload) });
        toast("已更新线索");
      } else {
        await api("/api/leads", { method: "POST", body: JSON.stringify(payload) });
        toast("线索已新增");
      }
      closeModal($("#leadModal"));
      await refreshAll();
    } catch (e) { toast(e.message, true); }
  }

  async function deleteLead(id, name) {
    if (!confirm(`确定删除「${name}」？此操作不可恢复。`)) return;
    try {
      await api(`/api/leads/${id}`, { method: "DELETE" });
      toast("已删除");
      await refreshAll();
    } catch (e) { toast(e.message, true); }
  }

  // 从服务端拉取单条线索
  async function findLead(id) {
    return await api(`/api/leads/${id}`).catch(() => null);
  }

  // 抓取官网提取联系方式
  async function enrichLead(lead) {
    if (!lead.website) { toast("该线索没有官网，无法提取联系方式", true); return; }
    toast("正在抓取官网提取联系方式…");
    try {
      const r = await api("/api/enrich", { method: "POST", body: JSON.stringify({ id: lead.id }) });
      if (r.error) { toast("提取失败：" + r.error, true); return; }
      const parts = [];
      if (r.found.phones.length) parts.push(`电话 ${r.found.phones.length} 个`);
      if (r.found.emails.length) parts.push(`邮箱 ${r.found.emails.length} 个`);
      toast(parts.length ? `已提取到 ${parts.join("、")}` : "官网已抓取，但未发现电话/邮箱");
      await refreshAll();
    } catch (e) { toast("提取失败：" + e.message, true); }
  }

  // ---- 事件委托：表格内操作 ----
  $("#leadRows").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (btn) {
      const id = btn.dataset.id;
      if (btn.dataset.act === "edit") {
        const lead = await findLead(id);
        if (lead) openLeadModal(lead);
      } else if (btn.dataset.act === "del") {
        const lead = await findLead(id);
        deleteLead(id, lead?.company || "");
      } else if (btn.dataset.act === "enrich") {
        const lead = await findLead(id);
        if (lead) enrichLead(lead);
      } else if (btn.dataset.act === "pitch") {
        const lead = await findLead(id);
        if (lead) openPitchModal(lead);
      }
      return;
    }
    const name = e.target.closest(".company-name");
    if (name) {
      const lead = await findLead(name.dataset.id);
      if (lead) openLeadModal(lead);
    }
  });

  $("#leadRows").addEventListener("change", async (e) => {
    const sel = e.target.closest(".status-select");
    if (!sel) return;
    try {
      await api(`/api/leads/${sel.dataset.id}`, {
        method: "PUT", body: JSON.stringify({ status: sel.value }),
      });
      toast("状态已更新");
      await refreshAll();
    } catch (err) { toast(err.message, true); }
  });

  // ---- 智能获客 ----
  function collectMineResults(results, backend) {
    const out = [];
    Object.entries(results || {}).forEach(([q, rs]) => {
      (rs || []).forEach((r) => out.push({ r, backend, query: q }));
    });
    return out;
  }

  function mineCategoryKey(c) {
    return (c || "").split(/[;；]/)[0].trim();
  }

  function mineCategories() {
    const cats = new Set();
    state.mineResults.forEach(({ r }) => {
      const k = mineCategoryKey(r.category);
      if (k) cats.add(k);
    });
    return [...cats].sort();
  }

  function resultToLead(r, backend, industry, region) {
    return {
      company: (r.company || r.title || r.name || "").trim(),
      phone: r.phone || "",
      email: r.email || "",
      address: r.address || "",
      website: (r.url && /^https?:\/\//.test(r.url)) ? r.url : "",
      industry: industry || "",
      region: r.city || r.district || region || "",
      business: (r.business_scope || r.category || r.status || r.snippet || "").slice(0, 500),
      tags: backend ? [backend] : [],
      notes: `来自「${backend}」搜索`,
    };
  }

  async function saveSearchResult(item) {
    const payload = resultToLead(item.r, item.backend, state.mineIndustry, state.mineRegion);
    if (!payload.company) { toast("该结果缺少公司名，无法存入", true); return; }
    try {
      await api("/api/leads", { method: "POST", body: JSON.stringify(payload) });
      toast(`已存入：${payload.company}`);
      await refreshAll();
    } catch (e) {
      if (/已存在|重复/.test(e.message)) toast(`「${payload.company}」已在线索库中`, true);
      else toast("存入失败：" + e.message, true);
    }
  }

  async function saveAllMine() {
    const items = state.mineResults
      .map((it) => resultToLead(it.r, it.backend, state.mineIndustry, state.mineRegion))
      .filter((l) => l.company);
    if (!items.length) { toast("没有可存入的结果", true); return; }
    if (!confirm(`确定把当前 ${items.length} 条搜索结果全部存入线索库？已存在的会自动跳过。`)) return;
    try {
      const r = await api("/api/import", { method: "POST", body: JSON.stringify({ leads: items }) });
      toast(`已存入 ${r.added} 条，跳过重复 ${items.length - r.added} 条`);
      await refreshAll();
    } catch (e) { toast("批量存入失败：" + e.message, true); }
  }

  async function saveGroup() {
    const items = state.mineResults
      .map((it) => resultToLead(it.r, it.backend, state.mineIndustry, state.mineRegion))
      .filter((l) => l.company);
    if (!items.length) { toast("没有可存入的结果", true); return; }
    const def = [state.mineIndustry, state.mineRegion, new Date().toISOString().slice(0, 10)]
      .filter(Boolean).join("·");
    const name = prompt("给这组线索起个名字（会存为线索库里的一个分组）：", def);
    if (name === null) return;
    const group = "组:" + (name.trim() || def);
    const withGroup = items.map((l) => ({
      ...l,
      tags: [...new Set([...(l.tags || []), group])],
    }));
    try {
      const r = await api("/api/import", { method: "POST", body: JSON.stringify({ leads: withGroup }) });
      toast(`已创建线索组「${group.replace(/^组:/, "")}」：新增 ${r.added} 条，跳过重复 ${items.length - r.added} 条`);
      await refreshAll();
    } catch (e) { toast("创建失败：" + e.message, true); }
  }

  async function loadGroups() {
    const box = $("#groupList");
    try {
      const data = await api("/api/leads?limit=500");
      const map = new Map();
      (data.leads || []).forEach((l) => (l.tags || []).forEach((t) => {
        if (t.startsWith("组:")) map.set(t, (map.get(t) || 0) + 1);
      }));
      const groups = [...map.entries()].sort((a, b) => b[1] - a[1]);
      if (!groups.length) {
        box.innerHTML = `<div class="empty">还没有分组。去「🚀 智能获客」搜索后，点「💾 创建一组线索」即可。</div>`;
        return;
      }
      box.innerHTML = groups.map(([t, c]) => `
        <div class="group-item" data-group="${esc(t)}">
          <span class="group-name">🗂️ ${esc(t.replace(/^组:/, ""))}</span>
          <span class="group-count">${c} 条</span>
          <span class="group-act">筛选 ›</span>
        </div>`).join("");
      $$("#groupList .group-item").forEach((el) => el.addEventListener("click", () => {
        closeModal($("#libraryModal"));
        $("#q").value = el.dataset.group;
        state.page = 0;
        loadLeads();
        toast(`已筛选：${el.dataset.group.replace(/^组:/, "")}`);
      }));
    } catch (e) {
      box.innerHTML = `<div class="empty">加载失败：${esc(e.message)}</div>`;
    }
  }

  function renderMineResults() {
    const box = $("#mineResult");
    let html = state.mineHeader || "";
    if (!state.mineResults.length) {
      box.innerHTML = html + `<div class="empty">无搜索结果</div>`;
      return;
    }
    const cats = mineCategories();
    if (cats.length) {
      html += `<h4>🏷️ 按行业分类筛选</h4><div class="cat-bar">` +
        `<span class="chip cat-chip ${state.mineCategory === "" ? "active" : ""}" data-cat="">全部</span>` +
        cats.map((c) => `<span class="chip cat-chip ${state.mineCategory === c ? "active" : ""}" data-cat="${esc(c)}">${esc(c)}</span>`).join("") +
        `</div>`;
    }
    const filtered = state.mineResults
      .map((it, gi) => ({ it, gi }))
      .filter(({ it }) => !state.mineCategory || mineCategoryKey(it.r.category) === state.mineCategory);
    html += `<h4>📄 搜索结果（${filtered.length} 条）
      <button class="btn btn-sm btn-primary" data-save-group>💾 创建一组线索</button></h4>`;
    filtered.forEach(({ it, gi }) => {
      const r = it.r;
      const title = r.title || r.company || r.name || "(无标题)";
      const link = r.url
        ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(title)}</a>`
        : `<span class="result-title-text">${esc(title)}</span>`;
      const meta = [];
      if (r.phone) meta.push(`📞 ${esc(r.phone)}`);
      if (r.address) meta.push(`📍 ${esc(r.address)}`);
      if (r.category) meta.push(`🏷️ ${esc(r.category)}`);
      if (r.status) meta.push(`📊 ${esc(r.status)}`);
      html += `<div class="result-item">
        <div class="result-title">${link}<button class="btn btn-sm btn-outline" data-save="${gi}">➕ 存入</button></div>
        ${meta.length ? `<div class="snip">${meta.join(" · ")}</div>` : ""}
        ${r.snippet ? `<div class="snip">${esc(r.snippet)}</div>` : ""}
      </div>`;
    });
    box.innerHTML = html;
  }

  async function runMine() {
    const industry = $("#m_industry").value.trim();
    const region = $("#m_region").value.trim();
    if (!industry || !region) { toast("请填写目标行业和地域", true); return; }
    const backend = $("#m_backend").value;
    const box = $("#mineResult");
    const wantAuto = $("#m_auto")?.checked;
    if (wantAuto) {
      if (!state.settings?.ai_configured) {
        toast("请先在「⚙️ 设置」里填写 AI API Key（一键获客需要 AI 筛选）", true);
        return;
      }
      const backends = [...document.querySelectorAll("#sourcesHint .src-chip.on")]
        .map((b) => b.dataset.src)
        .filter((s) => s && s !== "agent");
      if (!backends.length) {
        toast("请至少选择一个搜索源（点击上方按钮启用）", true);
        return;
      }
      await runAutoMine(industry, region, backends);
      return;
    }
    box.innerHTML = `<div class="empty">正在生成搜索策略…</div>`;
    try {
      const data = await api("/api/search", {
        method: "POST",
        body: JSON.stringify({
          industry, region,
          company_type: $("#m_company_type").value.trim(),
          keywords: $("#m_keywords").value.split(/[,，]/).map((s) => s.trim()).filter(Boolean),
          backend, num: 10,
        }),
      });
      state.mineIndustry = industry;
      state.mineRegion = region;
      state.mineBackend = backend;
      state.mineCategory = "";
      let header = "";
      if (data.queries?.length) {
        header += `<h4>🔍 建议搜索词（共 ${data.queries.length} 条）</h4>` +
          data.queries.map((q) => `<span class="chip">${esc(q)}</span>`).join("");
      }
      if (data.existing?.length) {
        header += `<h4>📋 已有公司（自动跳过 ${data.existing.length} 家）</h4>` +
          data.existing.map((c) => `<span class="chip">${esc(c)}</span>`).join("");
      }
      state.mineHeader = header;
      if (data.results) {
        state.mineResults = collectMineResults(data.results, backend);
        renderMineResults();
      } else {
        state.mineResults = [];
        box.innerHTML = header + `<div class="empty" style="padding:14px">Agent 模式：将以上搜索词交给 AI Agent 执行 web_search / web_fetch，提取联系方式后写回线索库。</div>`;
      }
    } catch (e) {
      box.innerHTML = `<div class="empty">获客失败：${esc(e.message)}</div>`;
    }
  }

  // ---- 一键获客（搜索 → AI 筛选 → 入库）----
  async function runAutoMine(industry, region, backends) {
    const box = $("#mineResult");
    const groupInput = $("#m_group")?.value.trim() || "";
    box.innerHTML = `<div class="empty">🤖 正在搜索并让 AI 筛选线索，请稍候（约 10~60 秒）…</div>`;
    try {
      const data = await api("/api/auto-mine", {
        method: "POST",
        body: JSON.stringify({
          industry, region,
          company_type: $("#m_company_type").value.trim(),
          keywords: $("#m_keywords").value.split(/[,，]/).map((s) => s.trim()).filter(Boolean),
          backends,
          group_name: groupInput,
          num: 10,
        }),
      });
      box.innerHTML = `
        <div class="auto-summary">
          <h4>✅ 已创建线索组「${esc(data.group_label)}」</h4>
          <p>搜索 <b>${data.scanned}</b> 条 · 去重 <b>${data.unique}</b> 家 · AI 保留 <b>${data.kept}</b> 家 · 入库 <b>${data.added}</b> 条（跳过重复 ${data.skipped} 条）</p>
          <p class="snip">${esc(data.note || "")} · 来源：${esc(data.backend || "")}</p>
          <div class="auto-actions">
            <button class="btn btn-sm btn-primary" data-goto-group="${esc(data.group)}">🗂️ 查看该分组</button>
            <button class="btn btn-sm btn-outline" data-go-library>📚 打开线索库</button>
          </div>
        </div>`;
      await refreshAll();
    } catch (e) {
      box.innerHTML = `<div class="empty">一键获客失败：${esc(e.message)}</div>`;
    }
  }

  // ---- 待跟进 / 提醒 ----
  async function loadFollowUps() {
    const data = await api("/api/reminders");
    const box = $("#followList");
    const groups = [
      { key: "overdue", label: "🔴 已逾期", cls: "overdue" },
      { key: "today", label: "🟡 今天到期", cls: "upcoming" },
      { key: "upcoming", label: "🟢 即将到期", cls: "upcoming" },
    ];
    const total = groups.reduce((n, g) => n + (data[g.key]?.length || 0), 0);
    if (!total) {
      box.innerHTML = `<div class="empty">近期无需跟进的线索 🎉</div>`;
      return;
    }
    box.innerHTML = groups.map((g) => {
      const items = data[g.key] || [];
      if (!items.length) return "";
      return `<h4 class="remind-head">${g.label}（${items.length}）</h4>` +
        items.map((it) => `
          <div class="follow-item ${g.cls}">
            <span class="co">${esc(it.lead.company)}</span>
            <span class="dt">${g.key === "overdue" ? "🔴 已逾期" : "🟡 待跟进"} · ${esc(it.date)}</span>
          </div>`).join("");
    }).join("");
  }

  // ---- 导出 ----
  async function doExport(fmt) {
    if (window.DEMO_MODE && typeof window.demoExport === "function") {
      window.demoExport(fmt);
      return;
    }
    try {
      const headers = {};
      if (state.token) headers["X-Auth-Token"] = state.token;
      const res = await fetch(`${API}/api/export?format=${fmt}`, { headers });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.error || `HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `leads.${fmt === "xlsx" ? "xlsx" : "csv"}`;
      a.click();
      URL.revokeObjectURL(url);
      toast(`已导出 ${fmt.toUpperCase()}`);
    } catch (e) { toast("导出失败：" + e.message, true); }
  }

  // ---- 鉴权 ----
  function showLogin() {
    openModal($("#loginModal"));
  }
  function hideLogin() {
    closeModal($("#loginModal"));
    $("#loginErr").textContent = "";
    $("#loginPass").value = "";
  }
  async function loadMe() {
    try {
      const me = await api("/api/me");
      state.me = me;
      if (me.auth !== false) {
        $("#userChip").style.display = "";
        $("#userChip").textContent = `👤 ${me.username}${me.role === "admin" ? "（管理员）" : ""}`;
        $("#btnLogout").style.display = "";
        $("#btnUsers").style.display = me.role === "admin" ? "" : "none";
      }
    } catch (e) {
      state.me = null;
      $("#userChip").style.display = "none";
      $("#btnLogout").style.display = "none";
      $("#btnUsers").style.display = "none";
    }
  }

  // ---- 密钥设置（演示版：使用者填入自己的 API Key）----
  function maskPlaceholder(ok, masked, label) {
    return ok ? `已配置：${masked}（如需更换请重新粘贴）` : `未配置，请粘贴${label}`;
  }
  async function loadSettings() {
    try {
      const s = await api("/api/settings");
      state.settings = s;
      $("#s_tyc").placeholder = maskPlaceholder(s.tyc_configured, s.tyc_masked, "天眼查开放平台 token");
      $("#s_amap").placeholder = maskPlaceholder(s.amap_configured, s.amap_masked, "高德开放平台 Web服务 Key");
      $("#s_serper").placeholder = maskPlaceholder(s.serper_configured, "", "serper.dev API Key");
      $("#s_ai").placeholder = maskPlaceholder(s.ai_configured, s.ai_masked, "AI API Key（DeepSeek / OpenAI 兼容）");
      if (s.ai_configured) {
        if (s.ai_base) $("#s_ai_base").placeholder = s.ai_base;
        if (s.ai_model) $("#s_ai_model").placeholder = s.ai_model;
      }
      if (!s.tyc_configured) {
        $("#settingsErr").textContent = "";
        openModal($("#settingsModal"));
      }
    } catch (e) {
      // 设置接口不可用时静默，不影响主流程
    }
  }
  async function saveSettings() {
    const tyc = $("#s_tyc").value.trim();
    const amap = $("#s_amap").value.trim();
    const serper = $("#s_serper").value.trim();
    const ai = $("#s_ai").value.trim();
    const aiBase = $("#s_ai_base").value.trim();
    const aiModel = $("#s_ai_model").value.trim();
    if (!tyc && !amap && !serper && !ai) {
      $("#settingsErr").textContent = "请至少填写天眼查 Token 或 AI API Key";
      return;
    }
    try {
      await api("/api/settings", {
        method: "POST",
        body: JSON.stringify({ tyc_token: tyc, amap_key: amap, serper_key: serper, ai_key: ai, ai_base: aiBase, ai_model: aiModel }),
      });
      hideSettings();
      toast("✅ 密钥已保存");
      await loadSettings();
      state.mineSources = null;
      if (!$("#mineModal").hidden) loadSources();
    } catch (e) {
      $("#settingsErr").textContent = e.message;
    }
  }
  function hideSettings() {
    closeModal($("#settingsModal"));
    $("#settingsErr").textContent = "";
    $("#s_tyc").value = "";
    $("#s_amap").value = "";
    $("#s_serper").value = "";
    $("#s_ai").value = "";
    $("#s_ai_base").value = "";
    $("#s_ai_model").value = "";
  }
  async function login() {
    const username = $("#loginUser").value.trim();
    const password = $("#loginPass").value;
    if (!username || !password) { $("#loginErr").textContent = "请输入用户名和密码"; return; }
    try {
      const r = await api("/api/login", { method: "POST", body: JSON.stringify({ username, password }) });
      state.token = r.token;
      localStorage.setItem("lr_token", r.token);
      hideLogin();
      toast(`欢迎，${r.username}`);
      await Promise.all([loadMe(), refreshAll()]);
    } catch (e) {
      $("#loginErr").textContent = e.message;
    }
  }
  async function logout() {
    try { await api("/api/logout", { method: "POST", body: "{}" }); } catch (e) {}
    state.token = "";
    localStorage.removeItem("lr_token");
    state.me = null;
    $("#userChip").style.display = "none";
    $("#btnLogout").style.display = "none";
    $("#btnUsers").style.display = "none";
    toast("已退出登录");
  }

  // ---- 触达文案 ----
  function openPitchModal(lead) {
    state.pitchLead = lead;
    $("#pitchTitle").textContent = `📧 触达文案：${lead.company}`;
    $("#pitchResult").innerHTML = `<div class="empty">选择语气和渠道，点击「生成文案」</div>`;
    const emails = (lead.email || "").split(/[;；,，]/).map((s) => s.trim()).filter(Boolean);
    $("#p_to").value = emails[0] || "";
    syncPitchChannel();
    openModal($("#pitchModal"));
  }
  function syncPitchChannel() {
    const isEmail = $("#p_channel").value === "email";
    $("#p_to_row").style.display = isEmail ? "" : "none";
    $("#btnSendPitch").style.display = isEmail ? "" : "none";
  }
  async function generatePitch() {
    if (!state.pitchLead) return;
    const box = $("#pitchResult");
    box.innerHTML = `<div class="empty">正在生成…</div>`;
    try {
      const data = await api("/api/outreach", {
        method: "POST",
        body: JSON.stringify({
          id: state.pitchLead.id,
          tone: $("#p_tone").value,
          channel: $("#p_channel").value,
        }),
      });
      let html = "";
      if (data.subject) html += `<h4>主题</h4><div class="pitch-block">${esc(data.subject)}</div>`;
      const content = data.body || data.content;
      if (content) html += `<h4>${data.body ? "正文" : "内容"}</h4><div class="pitch-block">${esc(content).replace(/\n/g, "<br>")}</div>`;
      box.innerHTML = html || `<div class="empty">未生成内容</div>`;
    } catch (e) {
      box.innerHTML = `<div class="empty">生成失败：${esc(e.message)}</div>`;
    }
  }
  async function copyPitch() {
    const el = $("#pitchResult");
    const text = el.innerText || "";
    if (!text.trim()) { toast("暂无可复制内容", true); return; }
    try {
      await navigator.clipboard.writeText(text);
      toast("已复制到剪贴板");
    } catch (e) {
      toast("复制失败，请手动选择复制", true);
    }
  }
  async function sendPitch() {
    toast("🔒 发信功能暂未开放，敬请期待", true);
  }

  // ---- 搜索源状态（可点击启用/关闭）----
  async function loadSources() {
    try {
      const data = await api("/api/sources");
      const sources = data.sources || [];
      if (!state.mineSources) {
        state.mineSources = new Set(
          sources.filter((s) => s.configured && s.name !== "agent").map((s) => s.name)
        );
      }
      $("#sourcesHint").innerHTML = sources.map((s) => {
        const selectable = !!s.configured && s.name !== "agent";
        const on = selectable && state.mineSources.has(s.name);
        const icon = s.name === "agent" ? "🤖" : on ? "✅" : "⚪";
        return `<button type="button" class="src-chip ${on ? "on" : "off"}" data-src="${esc(s.name)}" data-selectable="${selectable ? 1 : 0}" title="${esc(s.missing?.join("、") || "已配置")}"><span class="s-ico">${icon}</span> ${esc(s.label)}</button>`;
      }).join("") +
        `<div class="src-hint">ℹ️ 点击按钮可启用 / 关闭搜索源；演示版暂只开通天眼查与高德地图，其余接口在「⚙️ 设置」配置密钥后自动可用。</div>`;
    } catch (e) {
      $("#sourcesHint").innerHTML = "";
    }
  }

  function bindSourceChips() {
    $("#sourcesHint").addEventListener("click", (e) => {
      const chip = e.target.closest(".src-chip");
      if (!chip) return;
      const name = chip.dataset.src;
      if (chip.dataset.selectable !== "1") {
        if (name === "agent") {
          toast("Agent 模式需在 DSH 内由 AI 执行，网页版请选择具体搜索源", true);
        } else {
          const label = chip.textContent.replace(/^[✅⚪🤖]\s*/, "").trim();
          toast(`「${label}」暂未开通（演示版暂只开通天眼查与高德地图）`, true);
        }
        return;
      }
      const on = chip.classList.contains("on");
      if (on) {
        state.mineSources.delete(name);
        chip.classList.remove("on");
        chip.classList.add("off");
      } else {
        state.mineSources.add(name);
        chip.classList.add("on");
        chip.classList.remove("off");
      }
      chip.querySelector(".s-ico").textContent = on ? "⚪" : "✅";
    });
  }

  // ---- 用户管理 ----
  async function loadUsers() {
    try {
      const data = await api("/api/users");
      const box = $("#userList");
      if (!data.users.length) {
        box.innerHTML = `<div class="empty">暂无用户</div>`;
        return;
      }
      box.innerHTML = data.users.map((u) => `
        <div class="follow-item">
          <span class="co">${esc(u.username)} <span class="tag">${u.role === "admin" ? "管理员" : "普通用户"}</span></span>
          <span class="dt">
            <button class="icon-btn del" data-del-user="${esc(u.username)}" title="删除用户">🗑️</button>
          </span>
        </div>`).join("");
    } catch (e) {
      $("#userList").innerHTML = `<div class="empty">加载失败：${esc(e.message)}</div>`;
    }
  }
  async function addUser() {
    const username = $("#nu_name").value.trim();
    const password = $("#nu_pass").value;
    const role = $("#nu_role").value;
    if (!username || !password) { toast("请输入用户名和密码", true); return; }
    try {
      await api("/api/users", { method: "POST", body: JSON.stringify({ username, password, role }) });
      toast(`已添加用户 ${username}`);
      $("#nu_name").value = ""; $("#nu_pass").value = "";
      await loadUsers();
    } catch (e) { toast(e.message, true); }
  }
  async function deleteUser(username) {
    if (!confirm(`确定删除用户「${username}」？`)) return;
    try {
      await api(`/api/users/${encodeURIComponent(username)}`, { method: "DELETE" });
      toast(`已删除用户 ${username}`);
      await loadUsers();
    } catch (e) { toast(e.message, true); }
  }

  // ---- 刷新 ----
  async function refreshAll() {
    await Promise.all([loadStats(), loadLeads(), loadFacets()]);
  }

  // ---- 绑定 ----
  $("#btnAdd").addEventListener("click", () => openLeadModal(null));
  $("#btnSaveLead").addEventListener("click", saveLead);
  $("#btnAddContact").addEventListener("click", () => {
    const el = $("#contactList");
    el.insertAdjacentHTML("beforeend", `
      <div class="grid" style="margin-bottom:8px">
        <input class="input" data-c="name" placeholder="姓名"><input class="input" data-c="title" placeholder="职位">
        <input class="input" data-c="phone" placeholder="电话"><input class="input" data-c="email" placeholder="邮箱">
        <input class="input" data-c="wechat" placeholder="微信"><input class="input" data-c="linkedin" placeholder="LinkedIn">
      </div>`);
  });

  $("#btnMine").addEventListener("click", () => { openModal($("#mineModal")); loadSources(); });
  $("#btnLibrary").addEventListener("click", () => { openModal($("#libraryModal")); loadGroups(); });
  $("#btnGoMine").addEventListener("click", () => { closeModal($("#libraryModal")); openModal($("#mineModal")); loadSources(); });
  $("#btnRunMine").addEventListener("click", runMine);
  bindSourceChips();
  $("#mineResult").addEventListener("click", async (e) => {
    const save = e.target.closest("[data-save]");
    if (save) {
      const gi = +save.dataset.save;
      if (state.mineResults[gi]) await saveSearchResult(state.mineResults[gi]);
      return;
    }
    if (e.target.closest("[data-save-group]")) {
      await saveGroup();
      return;
    }
    if (e.target.closest("[data-save-all]")) {
      await saveAllMine();
      return;
    }
    const gotoGroup = e.target.closest("[data-goto-group]");
    if (gotoGroup) {
      closeModal($("#mineModal"));
      $("#q").value = gotoGroup.dataset.gotoGroup || "";
      state.page = 0;
      loadLeads();
      return;
    }
    if (e.target.closest("[data-go-library]")) {
      closeModal($("#mineModal"));
      openModal($("#libraryModal"));
      loadGroups();
      return;
    }
    const cat = e.target.closest("[data-cat]");
    if (cat) {
      state.mineCategory = cat.dataset.cat || "";
      renderMineResults();
    }
  });
  $("#btnFollowups").addEventListener("click", async () => {
    openModal($("#followModal"));
    await loadFollowUps();
  });
  $("#btnExportCsv").addEventListener("click", () => doExport("csv"));
  $("#btnExportXlsx").addEventListener("click", () => doExport("xlsx"));

  // 密钥设置 / 说明
  $("#btnSettings").addEventListener("click", () => { openModal($("#settingsModal")); loadSettings(); });
  $("#btnAbout").addEventListener("click", () => openModal($("#aboutModal")));
  $("#btnSaveSettings").addEventListener("click", saveSettings);
  $("#btnAboutSettings").addEventListener("click", () => { closeModal($("#aboutModal")); openModal($("#settingsModal")); });

  // 鉴权 / 触达 / 用户
  $("#btnLogin").addEventListener("click", login);
  const btnOpenLogin = $("#btnOpenLogin");
  if (btnOpenLogin) btnOpenLogin.addEventListener("click", () => openModal($("#loginModal")));
  document.addEventListener("keydown", (e) => {
    const tag = (document.activeElement && document.activeElement.tagName) || "";
    if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(tag)) {
      e.preventDefault();
      $("#q").focus();
    }
  });
  $("#loginModal").addEventListener("keydown", (e) => { if (e.key === "Enter") login(); });
  $("#btnLogout").addEventListener("click", logout);
  $("#btnGenPitch").addEventListener("click", generatePitch);
  $("#btnCopyPitch").addEventListener("click", copyPitch);
  $("#btnSendPitch").addEventListener("click", sendPitch);
  $("#p_channel").addEventListener("change", syncPitchChannel);
  $("#btnUsers").addEventListener("click", () => { openModal($("#usersModal")); loadUsers(); });
  $("#btnAddUser").addEventListener("click", addUser);
  $("#userList").addEventListener("click", (e) => {
    const b = e.target.closest("[data-del-user]");
    if (b) deleteUser(b.dataset.delUser);
  });

  $("#btnNext").addEventListener("click", () => {
    if ((state.page + 1) * state.limit < state.total) { state.page++; loadLeads(); }
  });
  $("#btnPrev").addEventListener("click", () => {
    if (state.page > 0) { state.page--; loadLeads(); }
  });

  $("#q").addEventListener("input", debounce(() => { state.page = 0; loadLeads(); }, 300));
  ["#fIndustry", "#fRegion", "#fStatus"].forEach((s) =>
    $(s).addEventListener("change", () => { state.page = 0; loadLeads(); }));

  // ---- 启动 ----
  (async () => {
    await loadMe().catch(() => {});
    await refreshAll().catch((e) => toast("初始化失败：" + e.message, true));
    await loadSettings().catch(() => {});
  })();
})();
