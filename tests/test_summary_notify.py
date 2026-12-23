"""汇总通知（summarize_notify.py）的单元测试。

矩阵模式改造后，各账号 job 只落盘快照、由汇总 job 合并成一条推送，
这里锁住合并规则：账号缺失要变成失败行、标题口径与正文行数要一致。
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import summarize_notify  # noqa: E402


def make_snapshot(index, username, ok=True, msg="", points="未获取", already_done=False):
    return {
        "account_index": index,
        "account_label": f"账号{index}",
        "total": 1,
        "success_count": 1 if ok else 0,
        "failed_count": 0 if ok else 1,
        "checked_at": "2026-12-24 00:42",
        "results": [{
            "username": username,
            "status": ok,
            "msg": msg,
            "points": points,
            "already_done": already_done,
        }],
    }


class SummarizeNotifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="summary-notify-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, snapshot, name=None):
        name = name or f"result-acc{snapshot['account_index']}.json"
        with io.open(os.path.join(self.tmp, name), "w", encoding="utf-8") as fp:
            json.dump(snapshot, fp, ensure_ascii=False)

    def test_all_success_single_title(self):
        for index in range(1, 6):
            self.write(make_snapshot(index, f"807***47{index}", points="100（约 ¥0.05）"))

        payload = summarize_notify.build_payload(
            summarize_notify.load_snapshots(self.tmp), 5, "mokeyPP/Rainyun-Qiandao",
            "https://example.com/run", "schedule")

        self.assertEqual(payload["title"], "✅ 雨云签到 5/5 成功")
        self.assertIn("触发方式: 定时任务", payload["content"])
        self.assertIn("总账户数: 5 | 成功: 5 | 失败: 0", payload["content"])
        # 每条明细单独一行，且顺序按账号序号
        self.assertEqual(payload["content"].count("807***47"), 5)
        self.assertLess(payload["content"].index("807***471"),
                        payload["content"].index("807***475"))

    def test_missing_account_becomes_failed_row(self):
        self.write(make_snapshot(1, "807***470", points="3800（约 ¥1.90）"))
        self.write(make_snapshot(3, "807***472", ok=False, msg="验证码拦截"))

        payload = summarize_notify.build_payload(
            summarize_notify.load_snapshots(self.tmp), 5, trigger="workflow_dispatch")

        self.assertEqual(payload["title"], "⚠️ 雨云签到 1/5 成功")
        self.assertEqual(payload["success"], 1)
        self.assertEqual(payload["failed"], 4)
        self.assertIn("2. 账号2: ❌ 失败 - 未产出结果", payload["content"])
        self.assertIn("3. 807***472: ❌ 失败 - 验证码拦截", payload["content"])

    def test_already_done_counted_in_title(self):
        self.write(make_snapshot(1, "807***470", already_done=True))
        self.write(make_snapshot(2, "807***471", already_done=True))

        payload = summarize_notify.build_payload(
            summarize_notify.load_snapshots(self.tmp), 2)

        self.assertEqual(payload["title"], "✅ 雨云签到 2/2 成功（2 个已完成）")

    def test_single_account_debug_mode(self):
        self.write(make_snapshot(3, "807***472", points="1500（约 ¥0.75）"))

        payload = summarize_notify.build_payload(
            summarize_notify.load_snapshots(self.tmp), 1)

        self.assertEqual(payload["title"], "✅ 雨云签到 1/1 成功")
        self.assertIn("1. 807***472: ✅ 成功", payload["content"])
        # 单账号调试不应把其余 4 个账号报成失败
        self.assertEqual(payload["failed"], 0)

    def test_no_snapshot_at_all_reports_all_failed(self):
        payload = summarize_notify.build_payload([], 5)

        self.assertEqual(payload["title"], "❌ 雨云签到 0/5 成功")
        self.assertEqual(payload["failed"], 5)
        self.assertIn("未产出结果", payload["content"])

    def test_broken_json_does_not_break_summary(self):
        self.write(make_snapshot(1, "807***470"))
        with io.open(os.path.join(self.tmp, "result-acc2.json"), "w", encoding="utf-8") as fp:
            fp.write("{ 半截文件")
        # artifact 目录里可能混入非本脚本的 JSON
        with io.open(os.path.join(self.tmp, "other.json"), "w", encoding="utf-8") as fp:
            json.dump({"unrelated": True}, fp)

        snapshots = summarize_notify.load_snapshots(self.tmp)
        payload = summarize_notify.build_payload(snapshots, 2)

        self.assertEqual(len(snapshots), 1)
        self.assertEqual(payload["title"], "⚠️ 雨云签到 1/2 成功")


if __name__ == "__main__":
    unittest.main()
