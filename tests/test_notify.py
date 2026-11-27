"""notify 测试：后端失败显式化，不伪装成功。"""
from __future__ import annotations

from ticketsniper.notify import (
    CompositeNotifier,
    NotifyResult,
    ServerChanNotifier,
)


def test_serverchan_without_key_reports_reason(monkeypatch):
    monkeypatch.delenv("SERVERCHAN_SENDKEY", raising=False)
    r = ServerChanNotifier().send("t", "b")
    assert r.ok is False
    assert "SERVERCHAN_SENDKEY" in r.reason


class _Fake:
    def __init__(self, name, ok, reason=""):
        self.name = name
        self.ok = ok
        self.reason = reason

    def send(self, title, body):
        assert title == "t" and body == "b"
        return NotifyResult(self.ok, self.reason)


def test_composite_all_ok():
    c = CompositeNotifier([_Fake("a", True), _Fake("b", True)])
    r = c.send("t", "b")
    assert r.ok is True
    assert "2 个后端" in r.reason


def test_composite_partial_failure_reports_which():
    c = CompositeNotifier([_Fake("a", True), _Fake("b", False, "挂了")])
    r = c.send("t", "b")
    assert r.ok is False
    assert "b: 挂了" in r.reason


def test_composite_backend_exception_isolated():
    class _Boom:
        name = "boom"

        def send(self, title, body):
            raise RuntimeError("炸了")

    c = CompositeNotifier([_Fake("a", True), _Boom()])
    r = c.send("t", "b")
    assert r.ok is False
    assert "boom 异常" in r.reason


def test_composite_empty():
    r = CompositeNotifier([]).send("t", "b")
    assert r.ok is True


def test_mac_script_single_line_no_bare_quotes():
    from ticketsniper.notify import _notification_script

    s = _notification_script('含"引号"标题', "多行\n内容")
    assert "\n" not in s
    assert '\\"' in s and '" "with"' not in s
    assert s.startswith("display notification") and "with title" in s
