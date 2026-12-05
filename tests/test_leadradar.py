"""B2B 获客雷达 · 单元测试（针对 SQLite 后端 + 业务服务层）。

运行：``python -m unittest discover -s tests -v``
"""
from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

# 必须在导入 service 之前设置数据目录环境变量（config.data_dir() 每次实时读取）
os.environ["LEADRADAR_DATA_DIR"] = str(
    Path(tempfile.mkdtemp(prefix="leadradar-test-"))
)

from leadlib import ai, db, enrich, mailer, search, service  # noqa: E402


class LeadServiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        service.init()

    @classmethod
    def tearDownClass(cls):
        # 清空测试库
        conn = db.connect()
        conn.execute("DELETE FROM leads")
        conn.execute("DELETE FROM search_history")
        conn.commit()
        conn.close()

    def tearDown(self):
        conn = db.connect()
        conn.execute("DELETE FROM leads")
        conn.execute("DELETE FROM search_history")
        conn.commit()
        conn.close()

    # ---- 增 ----
    def test_create_lead(self):
        lead = service.create_lead({
            "company": "深圳市星辰智能科技有限公司",
            "industry": "智能家居",
            "region": "深圳",
            "phone": "0755-88886666",
            "email": "info@xingchen.com",
            "tags": ["重点", "制造业"],
            "contacts": [{"name": "王经理", "title": "销售总监", "phone": "13800000000"}],
            "sources": [{"name": "官网", "url": "https://xingchen.com", "trusted": True}],
        })
        self.assertEqual(lead["company"], "深圳市星辰智能科技有限公司")
        self.assertEqual(lead["industry"], "智能家居")
        self.assertEqual(lead["status"], "new")
        self.assertEqual(lead["credibility"], 1)  # 1 个来源 → 1 分
        self.assertEqual(len(lead["contacts"]), 1)
        self.assertEqual(lead["contacts"][0]["name"], "王经理")
        self.assertEqual(lead["tags"], ["重点", "制造业"])
        self.assertTrue(lead["id"])

    def test_create_lead_empty_company_raises(self):
        with self.assertRaises(ValueError):
            service.create_lead({"company": "   "})

    def test_create_duplicate_raises(self):
        service.create_lead({"company": "深圳市华光电子有限公司", "region": "深圳"})
        with self.assertRaises(service.LeadExistsError):
            service.create_lead({"company": "深圳市华光电子有限公司", "region": "深圳"})

    def test_dup_suffix_variant_and_branch(self):
        # 公司后缀变体（有限公司 vs 股份有限公司）判重
        service.create_lead({"company": "深圳市华强北科技有限公司", "region": "深圳"})
        with self.assertRaises(service.LeadExistsError):
            service.create_lead({"company": "深圳市华强北科技股份有限公司", "region": "深圳"})
        # 尾字不同（分店 A/B）不判重
        a = service.create_lead({"company": "深圳测试餐厅A", "region": "深圳"})
        b = service.create_lead({"company": "深圳测试餐厅B", "region": "深圳"})
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(service.count_leads(), 3)

    # ---- 查 ----
    def test_get_lead_and_resolve(self):
        lead = service.create_lead({"company": "广州海纳电子有限公司", "region": "广州"})
        got = service.get_lead(lead["id"])
        self.assertEqual(got["company"], "广州海纳电子有限公司")
        resolved = service.resolve_lead_id(lead["id"][:8])
        self.assertEqual(resolved, lead["id"])

    def test_list_filters(self):
        service.create_lead({"company": "深圳智联科技有限公司", "industry": "AI 客服", "region": "深圳", "tags": ["saas"]})
        service.create_lead({"company": "上海云帆网络有限公司", "industry": "企业服务", "region": "上海"})
        service.create_lead({"company": "深圳极光智能有限公司", "industry": "AI 客服", "region": "深圳", "status": "contacted"})

        self.assertEqual(service.count_leads(), 3)
        self.assertEqual(service.count_leads(industry="AI 客服"), 2)
        self.assertEqual(service.count_leads(region="上海"), 1)
        self.assertEqual(service.count_leads(status="contacted"), 1)
        self.assertEqual(service.count_leads(tag="saas"), 1)
        self.assertEqual(service.count_leads(keyword="云帆"), 1)

    # ---- 改 ----
    def test_update_lead(self):
        lead = service.create_lead({"company": "杭州聚能科技有限公司", "region": "杭州"})
        updated = service.update_lead(lead["id"], {
            "status": "qualified",
            "notes": "已电话沟通，有明确采购意向",
            "tags": ["高意向"],
            "follow_up_date": "2026-12-20",
        })
        self.assertEqual(updated["status"], "qualified")
        self.assertEqual(updated["notes"], "已电话沟通，有明确采购意向")
        self.assertEqual(updated["tags"], ["高意向"])
        self.assertEqual(updated["follow_up_date"], "2026-12-20")
        self.assertIsNone(service.update_lead("nonexistent", {"status": "won"}))

    # ---- 删 ----
    def test_delete_lead(self):
        lead = service.create_lead({"company": "成都蓝鲸软件有限公司", "region": "成都"})
        self.assertTrue(service.delete_lead(lead["id"]))
        self.assertFalse(service.delete_lead(lead["id"]))
        self.assertEqual(service.count_leads(), 0)

    # ---- 统计 ----
    def test_stats(self):
        service.create_lead({"company": "深圳一号电子有限公司", "industry": "电子元器件", "region": "深圳", "phone": "0755-1", "status": "won"})
        service.create_lead({"company": "深圳二号电子有限公司", "industry": "电子元器件", "region": "深圳", "email": "a@b.com", "follow_up_date": (date.today() + timedelta(days=2)).isoformat()})
        s = service.stats()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["status"]["won"], 1)
        self.assertEqual(s["industry"]["电子元器件"], 2)
        self.assertEqual(s["region"]["深圳"], 2)
        self.assertEqual(s["has_phone"], 1)
        self.assertEqual(s["has_email"], 1)
        self.assertEqual(s["has_follow_up"], 1)

    # ---- 导入 ----
    def test_import_items(self):
        items = [
            {"company": "厦门晶圆半导体有限公司", "industry": "半导体", "region": "厦门"},
            {"company": "厦门晶圆半导体有限公司", "industry": "半导体", "region": "厦门"},  # 重复
            {"company": "福州海峡贸易有限公司", "industry": "贸易", "region": "福州"},
        ]
        added, total = service.import_items(items)
        self.assertEqual(added, 2)
        self.assertEqual(total, 2)

    # ---- 跟进 ----
    def test_follow_ups(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        far = (date.today() + timedelta(days=60)).isoformat()
        service.create_lead({"company": "逾期客户有限公司", "region": "深圳", "follow_up_date": yesterday})
        service.create_lead({"company": "即将到期客户有限公司", "region": "深圳", "follow_up_date": tomorrow})
        service.create_lead({"company": "远期客户有限公司", "region": "深圳", "follow_up_date": far})

        ups = service.follow_ups(days=7)
        names = [u["lead"]["company"] for u in ups]
        self.assertIn("逾期客户有限公司", names)
        self.assertIn("即将到期客户有限公司", names)
        self.assertNotIn("远期客户有限公司", names)
        overdue = {u["lead"]["company"]: u["overdue"] for u in ups}
        self.assertTrue(overdue["逾期客户有限公司"])

    # ---- 搜索历史 ----
    def test_search_history(self):
        service.log_search("深圳 智能家居", results=12, new_leads=8, industry="智能家居", region="深圳")
        entries = service.search_history()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["query"], "深圳 智能家居")
        self.assertEqual(entries[0]["results"], 12)
        self.assertEqual(entries[0]["new_leads"], 8)


class AuthAndFeatureTest(unittest.TestCase):
    """新增功能测试：鉴权 / 提醒 / 触达 / 搜索源。"""

    @classmethod
    def setUpClass(cls):
        service.init()

    def test_auth_flow(self):
        uname = "test_user_1"
        service.delete_user(uname)
        service.create_user(uname, "pass1234", "user")
        result = service.authenticate(uname, "pass1234")
        self.assertIsNotNone(result)
        self.assertEqual(result["username"], uname)
        self.assertEqual(result["role"], "user")
        self.assertTrue(result["token"])
        self.assertIsNone(service.authenticate(uname, "wrong"))
        self.assertEqual(service.check_token(result["token"])["username"], uname)
        service.logout(result["token"])
        self.assertIsNone(service.check_token(result["token"]))

    def test_duplicate_user_raises(self):
        service.delete_user("test_user_2")
        service.create_user("test_user_2", "pass1234", "user")
        with self.assertRaises(ValueError):
            service.create_user("test_user_2", "other", "admin")

    def test_reminders_buckets(self):
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tomorrow = (date.today() + timedelta(days=2)).isoformat()
        service.create_lead({"company": "提醒-逾期", "region": "深圳", "follow_up_date": yesterday})
        service.create_lead({"company": "提醒-今天", "region": "深圳", "follow_up_date": today})
        service.create_lead({"company": "提醒-未来", "region": "深圳", "follow_up_date": tomorrow})
        r = service.reminders()
        self.assertIn("提醒-逾期", [x["lead"]["company"] for x in r["overdue"]])
        self.assertIn("提醒-今天", [x["lead"]["company"] for x in r["today"]])
        self.assertIn("提醒-未来", [x["lead"]["company"] for x in r["upcoming"]])

    def test_outreach_template(self):
        lead = service.create_lead({"company": "触达测试有限公司", "industry": "软件", "region": "深圳"})
        pitch = service.generate_outreach(lead["id"], tone="专业", channel="email", use_llm=False)
        self.assertIn("触达测试有限公司", pitch["subject"])
        self.assertIn("软件", pitch["body"])
        pitch2 = service.generate_outreach(lead["id"], tone="简洁", channel="wechat", use_llm=False)
        self.assertIn("content", pitch2)
        self.assertIsNone(service.generate_outreach("nonexistent"))

    def test_sources_status(self):
        sources = search.sources_status()
        names = [s["name"] for s in sources]
        for expected in ("agent", "serper", "bing", "qcc", "tyc", "linkedin", "cnbiz", "amap"):
            self.assertIn(expected, names)

    def test_search_missing_keys(self):
        keys = ("QCC_API_KEY", "QCC_SECRET_KEY", "SERPER_API_KEY", "BING_API_KEY", "TYC_TOKEN", "CNBIZ_API_KEY", "AMAP_API_KEY")
        old = {k: os.environ.pop(k, None) for k in keys}
        try:
            with self.assertRaises(RuntimeError):
                search.run_search("qcc", ["测试"], 3)
            with self.assertRaises(RuntimeError):
                search.run_search("cnbiz", ["测试"], 3)
            with self.assertRaises(RuntimeError):
                search.run_search("tyc", ["测试"], 3)
            with self.assertRaises(RuntimeError):
                search.run_search("amap", ["测试"], 3)
            with self.assertRaises(ValueError):
                search.run_search("agent", ["测试"], 3)
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v


class ContactFeatureTest(unittest.TestCase):
    """联系方式提取 + SMTP 发送测试。"""

    @classmethod
    def setUpClass(cls):
        service.init()

    def test_enrich_extract(self):
        html = """
        <html><body>
        <p>联系电话：0755-88886666，手机 13800138000</p>
        <p>邮箱：sales@xingchen.cn</p>
        <a href="mailto:info@xingchen.cn">邮件</a>
        <a href="tel:4008001234">热线</a>
        </body></html>
        """
        c = enrich.extract_contacts(html)
        self.assertIn("0755-88886666", c["phones"])
        self.assertIn("13800138000", c["phones"])
        self.assertIn("sales@xingchen.cn", c["emails"])
        self.assertIn("info@xingchen.cn", c["emails"])

    def test_enrich_no_website(self):
        r = enrich.enrich_lead({"website": ""})
        self.assertIn("没有官网", r["error"])
        self.assertEqual(r["phones"], [])

    def test_enrich_service_no_website(self):
        lead = service.create_lead({"company": "无官网测试公司", "region": "深圳"})
        r = service.enrich_lead(lead["id"])
        self.assertIsNotNone(r)
        self.assertIn("没有官网", r["error"])
        self.assertEqual(r["found"]["phones"], [])

    def test_mailer_missing_config(self):
        old = {k: os.environ.pop(k, None) for k in (
            "LEADRADAR_SMTP_HOST", "LEADRADAR_SMTP_USER", "LEADRADAR_SMTP_PASSWORD",
        )}
        try:
            with self.assertRaises(ValueError):
                mailer.send_email("a@b.com", "主题", "正文")
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v

    def test_normalize_site_url(self):
        self.assertEqual(search._normalize_site_url("www.baidu.com"), "https://www.baidu.com")
        self.assertEqual(search._normalize_site_url("https://a.com; b.com"), "https://a.com")
        self.assertEqual(search._normalize_site_url(["x.com", "y.com"]), "https://x.com")
        self.assertEqual(search._normalize_site_url(""), "")

    def test_find_website_empty(self):
        self.assertEqual(enrich.find_website(""), "")

    # ---- 一键获客 / AI 筛选 ----
    def test_ai_extract_json(self):
        self.assertEqual(ai.extract_json('{"keep":[{"i":0}]}'), {"keep": [{"i": 0}]})
        self.assertEqual(ai.extract_json('```json\n[1, 2]\n```'), [1, 2])
        self.assertIsNone(ai.extract_json("不是 JSON"))

    def test_screen_items_no_ai(self):
        old = {k: os.environ.pop(k, None) for k in ("LEADRADAR_LLM_KEY", "DEEPSEEK_API_KEY")}
        try:
            items = [{"company": "甲公司"}, {"company": "乙公司"}]
            keep, note = service.screen_items(items, "科技", "深圳", "生产商")
            self.assertEqual(keep, [0, 1])
            self.assertIn("未配置", note)
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v

    def test_result_to_lead(self):
        r = service.result_to_lead(
            {"title": "测试公司", "address": "深圳南山", "phone": "13800138000",
             "url": "https://x.com", "snippet": "经营范围：软件开发", "backend": "amap"},
            industry="科技", region="深圳",
        )
        self.assertEqual(r["company"], "测试公司")
        self.assertEqual(r["region"], "深圳")
        self.assertEqual(r["website"], "https://x.com")
        self.assertEqual(r["industry"], "科技")

    def test_auto_mine_requires_region(self):
        with self.assertRaises(ValueError):
            service.auto_mine(industry="", region="")

    def test_auto_mine_flow(self):
        from unittest import mock

        items = {
            "q1": [
                {"title": "Alpha 科技有限公司", "address": "深圳南山", "phone": "13800000001",
                 "url": "https://alpha.example.com", "snippet": "软件开发"},
                {"title": "企业黄页导航", "snippet": "企业目录"},
            ]
        }
        with mock.patch("leadlib.search.run_search", return_value=items), \
                mock.patch("leadlib.ai.configured", return_value=True), \
                mock.patch("leadlib.ai.chat", return_value='{"keep":[{"i":0}],"drop":[{"i":1}]}'):
            r = service.auto_mine(industry="科技", region="深圳", backend="amap",
                                  group_name="测试组-自动", use_ai=True)
        self.assertEqual(r["added"], 1)
        self.assertEqual(r["kept"], 1)
        self.assertIn("组:测试组-自动", r["group"])
        found = service.list_leads(company="Alpha 科技有限公司")
        self.assertTrue(found)
        self.assertIn("组:测试组-自动", found[0]["tags"])


if __name__ == "__main__":
    unittest.main()
