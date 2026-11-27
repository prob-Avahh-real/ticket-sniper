"""CLI 摘要/输出契约测试。"""
from __future__ import annotations

from ticketsniper.cli import _STATUS_CN, _snapshot_summary
from ticketsniper.core.models import EventSnapshot, SeatKind


def _snap(status: str, **raw_extra) -> EventSnapshot:
    raw = {"status_source": "buyBtnStatus=204", **raw_extra}
    return EventSnapshot(
        url="u", platform="damai", kind=SeatKind.TIER_ONLY,
        title="标题", status=status, has_seatmap=False, raw=raw,
    )


def test_status_cn_covers_all():
    assert _STATUS_CN["NOT_FOUND"] == "页面不存在/已下架"
    assert _STATUS_CN["ON_SALE"] == "在售"


def test_summary_shows_status_source():
    s = _snapshot_summary(_snap("ON_SALE"))
    assert "状态: ON_SALE（在售）" in s
    assert "状态依据: buyBtnStatus=204" in s


def test_summary_not_found():
    s = _snapshot_summary(_snap("NOT_FOUND", status_source="page_404"))
    assert "NOT_FOUND（页面不存在/已下架）" in s


def test_summary_omits_price_when_name_is_price():
    snap = _snap("SOLD_OUT", status_source="dom:缺货登记")
    snap.tiers = [{"tier_id": "s0", "name": "220", "price": 220.0, "note": "缺货登记"}]
    s = _snapshot_summary(snap)
    assert "[缺货登记] 220" in s
    assert "[缺货登记] ¥220" not in s
