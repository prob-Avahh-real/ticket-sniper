"""适配器注册表与流程规划测试：配置完整性 + kind 分流。"""
from datetime import datetime, timedelta, timezone

from ticketsniper.core.models import EventSnapshot, GrabTask, SeatKind, ZonePref
from ticketsniper.platforms import REGISTRY

CST = timezone(timedelta(hours=8))


def test_registry_nonempty_and_unique():
    assert len(REGISTRY) >= 9
    names = [a.name for a in REGISTRY.values()]
    assert len(names) == len(set(names))


def test_every_adapter_has_core_config():
    for a in REGISTRY.values():
        assert a.url_patterns, a.name
        assert a.display_name and a.regions, a.name
        assert a.selectors.get("profile_dir"), a.name
        if a.default_kind == SeatKind.QUEUE:
            assert a.selectors.get("checkout"), a.name
            assert a.selectors.get("queue_waiting_room"), a.name
        elif a.default_kind == SeatKind.BALLOT:
            assert a.selectors.get("waitlist_button"), a.name
        else:
            assert a.selectors.get("buy_button"), a.name


def test_plan_generates_steps_for_each_kind():
    t0 = datetime(2026, 12, 1, 12, 0, tzinfo=CST)
    task = GrabTask(
        task_id="t", platform="x", event_url="https://x", event_name="x",
        show_time=t0, onsale_time=t0,
        prefs=[ZonePref(name="内场", priority=1, section_keywords=("内场",))],
    )
    for a in REGISTRY.values():
        for kind in SeatKind:
            snap = EventSnapshot(url="https://x", platform=a.name, kind=kind)
            steps = a.plan(task, snap)
            assert steps and steps[0].name == "collect", (a.name, kind)
            assert steps[-1].name == "apply", (a.name, kind)


def test_classify_kind_upgrades_tier_to_seatmap():
    damai = REGISTRY["damai"]
    snap = EventSnapshot(url="https://x", platform="damai",
                         kind=SeatKind.TIER_ONLY, has_seatmap=True)
    assert damai.classify_kind(snap) == SeatKind.SEATMAP
    tm = REGISTRY["ticketmaster"]
    snap2 = EventSnapshot(url="https://x", platform="ticketmaster",
                          kind=SeatKind.QUEUE, has_seatmap=True)
    assert tm.classify_kind(snap2) == SeatKind.QUEUE  # 队列平台不被覆盖
