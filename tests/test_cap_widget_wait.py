# -*- coding: utf-8 -*-
"""v3.0 回归测试：Cap 组件未挂载（no-widget）的处理链路。

2026-12-22 线上失败日志为「弹窗容器: True | Cap组件: False」「Cap 状态: no-widget」，
即 cap-widget 从未渲染，PoW 根本没开始。旧实现把这种情况和「trigger 点不到」当成
同一件事，只固定等 15 秒，等于白等。本文件锁定新增的探测 / 诊断 / 补注 /
促发重新渲染几条分支的行为。

运行：python -m unittest discover -s tests -v
"""

import json
import logging
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)

import rainyun  # noqa: E402


class CapProbeDescribeTests(unittest.TestCase):
    """describe_cap_probe 必须区分「脚本未注册」与「未渲染」。"""

    def test_no_widget_reports_defined_flag(self):
        self.assertIn("no-widget", rainyun.describe_cap_probe(
            {'count': 0, 'defined': False}))
        self.assertIn("defined=False", rainyun.describe_cap_probe(
            {'count': 0, 'defined': False}))
        self.assertIn("defined=True", rainyun.describe_cap_probe(
            {'count': 0, 'defined': True}))

    def test_widget_present_lists_key_fields(self):
        text = rainyun.describe_cap_probe({
            'count': 1, 'defined': True, 'state': 'idle', 'hasRoot': True,
            'hasTrigger': False, 'triggerDisabled': None, 'visible': True})
        self.assertIn("widgets=1", text)
        self.assertIn("hasTrigger=False", text)

    def test_empty_probe_is_reported_as_read_failure(self):
        self.assertEqual(rainyun.describe_cap_probe({}), "读取失败")


class CapProbeReadTests(unittest.TestCase):
    """probe_cap_widget 只做解析，任何异常都不能把签到流程带崩。"""

    def test_parses_probe_json(self):
        driver = MagicMock()
        driver.execute_script.return_value = json.dumps({'count': 0, 'defined': False})
        self.assertFalse(rainyun.probe_cap_widget(driver)['defined'])

    def test_execute_script_error_returns_empty_dict(self):
        driver = MagicMock()
        driver.execute_script.side_effect = RuntimeError("boom")
        self.assertEqual(rainyun.probe_cap_widget(driver), {})

    def test_unparsable_payload_returns_empty_dict(self):
        driver = MagicMock()
        driver.execute_script.return_value = "not-json"
        self.assertEqual(rainyun.probe_cap_widget(driver), {})


class CapAssetRepairTests(unittest.TestCase):
    """补注脚本只在自定义元素未注册时发生，且失败要降级成日志。"""

    def test_already_defined_does_not_reinject(self):
        driver = MagicMock()
        driver.execute_script.return_value = "already-defined"
        logger_adapter = MagicMock()
        self.assertEqual(
            rainyun.repair_cap_asset(driver, logger_adapter), "already-defined")
        logger_adapter.warning.assert_called_once()

    def test_exception_is_degraded_to_error_string(self):
        driver = MagicMock()
        driver.execute_script.side_effect = RuntimeError("boom")
        self.assertEqual(rainyun.repair_cap_asset(driver, MagicMock()), "error")


class ClickCapTriggerMountWaitTests(unittest.TestCase):
    """组件未挂载时不能直接判失败：要边等边促发重新渲染。"""

    MODULES = {'By': MagicMock(), 'ActionChains': MagicMock()}

    def _driver(self, probe_seq, click_state="clicked"):
        driver = MagicMock()
        remaining = list(probe_seq)

        def fake_script(script_text, *args):
            if "customElements" in script_text:
                if remaining:
                    return json.dumps(remaining.pop(0))
                return json.dumps({'count': 0, 'defined': False})
            if "captcha-trigger" in script_text:
                return click_state
            return None

        driver.execute_script.side_effect = fake_script
        driver.find_elements.return_value = [MagicMock()]
        return driver

    def test_retrigger_invoked_while_component_missing(self):
        driver = self._driver([{'count': 0, 'defined': True}] * 4)
        retrigger = MagicMock(return_value=False)
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES), \
                patch.object(rainyun, "CAP_WIDGET_RELOAD_INTERVAL", 0):
            ok = rainyun.click_cap_trigger(
                driver, 0.05, MagicMock(), retrigger=retrigger)
        self.assertFalse(ok)
        self.assertTrue(retrigger.called)

    def test_clicks_trigger_once_component_renders(self):
        driver = self._driver([
            {'count': 0, 'defined': True},
            {'count': 1, 'defined': True},
        ])
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES):
            ok = rainyun.click_cap_trigger(driver, 3, MagicMock())
        self.assertTrue(ok)

    def test_component_ready_with_retrigger_does_not_raise(self):
        # 回归：now 只在「组件未挂载」分支里赋值时，组件一渲染就会 NameError
        driver = self._driver([{'count': 1, 'defined': True}])
        retrigger = MagicMock()
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES):
            ok = rainyun.click_cap_trigger(
                driver, 3, MagicMock(), retrigger=retrigger)
        self.assertTrue(ok)
        self.assertFalse(retrigger.called)

    def test_unregistered_element_triggers_script_repair(self):
        driver = self._driver([{'count': 0, 'defined': False}] * 3)
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES), \
                patch.object(rainyun, "repair_cap_asset") as repair, \
                patch.object(rainyun, "CAP_WIDGET_RELOAD_INTERVAL", 999):
            rainyun.click_cap_trigger(driver, 0.05, MagicMock())
        self.assertTrue(repair.called)


class ReopenCheckinModalTests(unittest.TestCase):
    """弹窗还开着时不能重复点奖励按钮（会多打一次无 token 的提交）。"""

    MODULES = {'By': MagicMock(), 'ActionChains': MagicMock()}

    def test_no_action_when_modal_still_open(self):
        driver = MagicMock()
        reward = MagicMock()
        reward.is_displayed.return_value = True
        driver.find_elements.side_effect = lambda by, selector: [reward]
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES):
            self.assertFalse(rainyun.reopen_checkin_modal(driver, MagicMock()))

    def test_reopens_entry_when_modal_gone(self):
        driver = MagicMock()
        closed_reward = MagicMock()
        closed_reward.is_displayed.return_value = False
        task = MagicMock()
        task.is_displayed.return_value = True
        task.text = "去签到"

        def fake_find(by, selector):
            if selector == rainyun.NEW_REWARD_CSS:
                return [closed_reward]
            return [task]

        driver.find_elements.side_effect = fake_find
        with patch.object(rainyun, "import_selenium_modules",
                          return_value=self.MODULES):
            self.assertTrue(rainyun.reopen_checkin_modal(driver, MagicMock()))
        task.click.assert_called_once()


if __name__ == "__main__":
    unittest.main()
