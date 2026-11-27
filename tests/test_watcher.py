"""开售监听循环测试（纯逻辑，无浏览器）。"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from ticketsniper.core.models import EventSnapshot, SeatKind
from ticketsniper.watcher import WatchConfig, next_wait_s, watch

TZ = timezone(timedelta(hours=8))


def _snap(status: str, onsale: datetime | None = None) -> EventSnapshot:
    return EventSnapshot(
        url="u", platform="damai", kind=SeatKind.TIER_ONLY, title="t",
        status=status, has_seatmap=False, raw={}, onsale_time=onsale,
    )


def test_next_wait_far_onsale_capped_by_max_interval():
    now = datetime(2026, 11, 27, 12, 0, tzinfo=TZ)
    onsale = now + timedelta(hours=3)
    cfg = WatchConfig(interval_s=60, pre_window_s=10, poll_jitter_s=0, max_interval_s=300)
    wait, reason = next_wait_s(_snap("PRESALE", onsale), now, cfg)
    assert wait == 300
    assert "开售前待机" in reason


def test_next_wait_near_onsale_sleeps_to_window():
    now = datetime(2026, 11, 27, 12, 0, tzinfo=TZ)
    onsale = now + timedelta(seconds=95)  # 窗口 10s → 85s 后高频
    cfg = WatchConfig(interval_s=60, pre_window_s=10, poll_jitter_s=0, max_interval_s=300)
    wait, _ = next_wait_s(_snap("PRESALE", onsale), now, cfg)
    assert wait == 85


def test_next_wait_past_onsale_falls_back_to_interval():
    now = datetime(2026, 11, 27, 12, 0, tzinfo=TZ)
    onsale = now - timedelta(minutes=1)
    cfg = WatchConfig(interval_s=60, pre_window_s=10, poll_jitter_s=0)
    wait, reason = next_wait_s(_snap("PRESALE", onsale), now, cfg)
    assert wait == 60
    assert "常规轮询" in reason


def test_next_wait_no_onsale_time_uses_interval():
    now = datetime(2026, 11, 27, 12, 0, tzinfo=TZ)
    cfg = WatchConfig(interval_s=30, pre_window_s=10, poll_jitter_s=0)
    wait, _ = next_wait_s(_snap("NOT_ON_SALE", None), now, cfg)
    assert wait == 30


def test_watch_notifies_and_stops_on_sale():
    calls = []

    def run():
        states = iter(["PRESALE", "ON_SALE"])

        async def collect():
            return _snap(next(states))

        async def on_event(msg, snap):
            calls.append(msg)

        return asyncio.run(
            watch(collect, cfg=WatchConfig(interval_s=0.01, poll_jitter_s=0), on_event=on_event)
        )

    final = run()
    assert final.status == "ON_SALE"
    assert any("已开售" in m for m in calls)
    assert any("状态变化: PRESALE → ON_SALE" in m for m in calls)


def test_watch_reports_status_change_then_max_wait():
    def run():
        states = iter(["SOLD_OUT", "NOT_ON_SALE"] + ["NOT_ON_SALE"] * 5000)

        async def collect():
            return _snap(next(states))

        events = []

        async def on_event(msg, snap):
            events.append(msg)

        final = asyncio.run(
            watch(
                collect,
                cfg=WatchConfig(interval_s=0.01, poll_jitter_s=0, max_wait_s=1),
                on_event=on_event,
            )
        )
        return final, events

    final, events = run()
    assert final.status == "NOT_ON_SALE"
    assert any("状态变化: SOLD_OUT → NOT_ON_SALE" in m for m in events)
