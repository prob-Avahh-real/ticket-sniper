"""座位策略引擎测试：strict / tier_only / any / 连座 / 价格 / 排数 / 中间偏好。"""
from datetime import datetime, timedelta, timezone

from ticketsniper.core.models import Downgrade, GrabTask, SeatCandidate, ZonePref
from ticketsniper.core.seats import select_seats

CST = timezone(timedelta(hours=8))


def seat(section, row, num, x=0.0, price=100, tier="inner", tier_name="内场票", available=True):
    return SeatCandidate(
        section=section, row=row, seat=str(num), x_norm=x, price=price,
        tier_id=tier, tier_name=tier_name, available=available,
    )


def task(prefs, n=1, downgrade=Downgrade.STRICT, cap=None):
    t0 = datetime(2026, 12, 1, 12, 0, tzinfo=CST)
    return GrabTask(
        task_id="t1", platform="mock", event_url="https://x", event_name="x",
        show_time=t0, onsale_time=t0, prefs=prefs, n_tickets=n,
        downgrade=downgrade, max_price_cap=cap,
    )


INNER_A = ZonePref(
    name="内场A区", priority=1,
    section_keywords=("内场A",), tier_keywords=("内场票",), is_inner=True,
)


def test_strict_picks_inner_front_row_and_center():
    cands = [
        seat("内场A区", 2, 1, x=0.10),
        seat("内场A区", 2, 2, x=0.20),
        seat("内场A区", 2, 3, x=0.30),
        seat("看台一区", 1, 1, x=-0.80, price=60, tier="stand", tier_name="看台票"),
    ]
    d = select_seats(cands, task([INNER_A]))
    assert d.ok and d.zone == "内场A区"
    assert d.picks[0].row == 2 and d.picks[0].seat == "1"  # 同排取离中线最近
    assert d.reason.startswith("内场A区")


def test_contiguous_two_seats_skips_gap():
    cands = [seat("内场A区", 1, i, x=0.0) for i in (1, 2, 4)]  # 3 号已售
    d = select_seats(cands, task([INNER_A], n=2))
    assert d.ok and [c.seat for c in d.picks] == ["1", "2"]


def test_strict_gives_up_when_inner_empty():
    cands = [seat("看台一区", 1, 1, x=0.0, price=60, tier="stand", tier_name="看台票")]
    d = select_seats(cands, task([INNER_A], downgrade=Downgrade.STRICT))
    assert not d.ok and "放弃" in d.reason and d.log


def test_no_prefs_strict_gives_up_with_reason():
    cands = [seat("看台一区", 1, 1, x=0.0, price=60, tier="stand", tier_name="看台票")]
    d = select_seats(cands, task([]))
    assert not d.ok and "未配置目标区域" in d.reason


def test_tier_only_falls_back_to_same_tier_other_section():
    cands = [seat("内场B区", 5, i, x=0.0) for i in (1, 2)]
    d = select_seats(cands, task([INNER_A], n=2, downgrade=Downgrade.TIER_ONLY))
    assert d.ok and d.picks[0].section == "内场B区" and d.zone == "同票档保底"


def test_any_respects_price_cap():
    cands = [
        seat("看台一区", 1, 1, x=0.0, price=60, tier="stand", tier_name="看台票"),
        seat("内场A区", 1, 2, x=0.0, price=680),
    ]
    d = select_seats(cands, task([INNER_A], downgrade=Downgrade.ANY, cap=200))
    assert d.ok and d.picks[0].section == "看台一区"


def test_max_row_excludes_back_rows():
    z = ZonePref(name="内场A区", priority=1, section_keywords=("内场A",), max_row=8)
    cands = [seat("内场A区", 9, 1, x=0.0), seat("内场A区", 3, 2, x=0.0)]
    d = select_seats(cands, task([z]))
    assert d.ok and d.picks[0].row == 3


def test_zone_price_cap():
    z = ZonePref(name="内场A区", priority=1, section_keywords=("内场A",), max_price=400)
    cands = [seat("内场A区", 1, 1, x=0.0, price=680), seat("内场A区", 2, 2, x=0.0, price=380)]
    d = select_seats(cands, task([z]))
    assert d.ok and d.picks[0].price == 380


def test_unavailable_seats_never_picked():
    cands = [
        seat("内场A区", 1, 1, x=0.0, available=False),
        seat("内场A区", 2, 2, x=0.0),
    ]
    d = select_seats(cands, task([INNER_A]))
    assert d.ok and d.picks[0].row == 2
