# -*- coding: utf-8 -*-
"""cockpit 模式单元测试 (合成数据, 不连真实 Cockpit)。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from codex_auto_resume.cockpit_quota import (  # noqa: E402
    CockpitQuota, member_ready_at, member_usable, parse_member_quota, pool_status,
)


def payload(hourly, weekly, h_reset=2000, w_reset=9000):
    return {"quota": {"data": {
        "hourly": {"remainingPercent": hourly, "resetAt": h_reset, "windowMinutes": 300},
        "weekly": {"remainingPercent": weekly, "resetAt": w_reset, "windowMinutes": 10080},
    }, "status": "available"}}


def member(mid, hourly, weekly, paused=False, **kw):
    return {"account_id": mid, "paused": paused,
            "quota": parse_member_quota(payload(hourly, weekly, **kw))}


class ParseTest(unittest.TestCase):
    def test_parse(self):
        q = parse_member_quota(payload(0, 45))
        self.assertEqual(q["hourly"]["remaining_percent"], 0.0)
        self.assertEqual(q["weekly"]["reset_at"], 9000)

    def test_parse_missing(self):
        self.assertEqual(parse_member_quota(None), {"hourly": None, "weekly": None})
        self.assertEqual(parse_member_quota({"quota": {}}),
                         {"hourly": None, "weekly": None})


class PoolTest(unittest.TestCase):
    def test_usable(self):
        self.assertTrue(member_usable(parse_member_quota(payload(10, 45))))
        self.assertFalse(member_usable(parse_member_quota(payload(0, 45))))
        self.assertFalse(member_usable(parse_member_quota(payload(10, 0))))

    def test_ready_at(self):
        self.assertEqual(member_ready_at(parse_member_quota(payload(0, 45))), 2000)
        self.assertEqual(member_ready_at(parse_member_quota(payload(0, 0))), 9000)
        self.assertEqual(member_ready_at(parse_member_quota(payload(5, 5))), 0)

    def test_pool_available_via_second_member(self):
        st = pool_status([member("a", 0, 45), member("b", 20, 53)])
        self.assertTrue(st["available"])
        self.assertEqual(st["usable_member"]["account_id"], "b")

    def test_pool_blocked_earliest(self):
        st = pool_status([member("a", 0, 45, h_reset=3000),
                          member("b", 0, 53, h_reset=2000)])
        self.assertFalse(st["available"])
        self.assertEqual(st["earliest_reset_at"], 2000)

    def test_paused_and_error_ignored(self):
        bad = member("a", 50, 50, paused=True)
        err = {"account_id": "b", "paused": False, "error": "boom"}
        st = pool_status([bad, err, member("c", 0, 10, h_reset=1234)])
        self.assertFalse(st["available"])
        self.assertEqual(st["earliest_reset_at"], 1234)


class FakeClient(object):
    def __init__(self, members, quotas):
        self._members, self._quotas = members, quotas

    def members(self):
        return self._members

    def quota(self, account_id, refresh=True):
        value = self._quotas[account_id]
        if isinstance(value, Exception):
            raise value
        return parse_member_quota(value)


class ReaderTest(unittest.TestCase):
    def _reader(self, members, quotas):
        reader = CockpitQuota.__new__(CockpitQuota)
        reader.client = FakeClient(members, quotas)
        reader.last_pool = None
        reader.last_error = ""
        return reader

    def test_read_available_snapshot(self):
        reader = self._reader(
            [{"account_id": "a", "paused": False}, {"account_id": "b", "paused": False}],
            {"a": payload(0, 45), "b": payload(20, 53)})
        snap = reader.read(1000.0)
        self.assertEqual(snap.source, "cockpit")
        self.assertEqual(snap.primary.used_percent, 80.0)
        self.assertTrue(reader.last_pool["available"])

    def test_read_blocked_snapshot_earliest(self):
        reader = self._reader(
            [{"account_id": "a", "paused": False}],
            {"a": payload(0, 45, h_reset=2000)})
        snap = reader.read(1000.0)
        self.assertEqual(snap.primary.used_percent, 100.0)
        self.assertEqual(snap.primary.resets_at, 2000)
        self.assertFalse(reader.last_pool["available"])

    def test_single_member_error_not_fatal(self):
        reader = self._reader(
            [{"account_id": "a", "paused": False}, {"account_id": "b", "paused": False}],
            {"a": RuntimeError("operation_failed"), "b": payload(20, 53)})
        snap = reader.read(1000.0)
        self.assertIsNotNone(snap)
        self.assertTrue(reader.last_pool["available"])

    def test_redeem_disabled(self):
        reader = self._reader([], {})
        snap, note = reader.try_redeem("snap", None, 0.0)
        self.assertEqual((snap, note), ("snap", ""))


if __name__ == "__main__":
    unittest.main()
