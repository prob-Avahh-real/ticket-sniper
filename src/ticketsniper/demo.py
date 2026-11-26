"""原型演示：内场优先策略在合成场馆上的决策输出。

作用：作为回归基准（demo 输出异常 = 引擎坏了）+ 向用户展示策略行为。
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from .core.models import Downgrade, GrabTask, SeatCandidate, ZonePref
from .core.seats import select_seats

CST = timezone(timedelta(hours=8))


def _venue() -> list[SeatCandidate]:
    out: list[SeatCandidate] = []

    def add(section, row, n, price, tier_id, tier_name, x0, dx):
        for i in range(n):
            out.append(
                SeatCandidate(
                    section=section,
                    row=row,
                    seat=str(i + 1),
                    x_norm=round(x0 + i * dx, 3),
                    price=price,
                    tier_id=tier_id,
                    tier_name=tier_name,
                )
            )

    for r in range(1, 6):    add("内场VIP区", r, 10, 680, "vip", "内场票", -0.40, 0.08)
    for r in range(1, 9):    add("内场A区", r, 12, 480, "inner_a", "内场票", -0.48, 0.09)
    for r in range(5, 13):   add("内场B区", r, 14, 380, "inner_b", "内场票", -0.49, 0.075)
    for r in range(1, 21):   add("看台一区", r, 16, 180, "stand", "看台票", -0.90, 0.12)
    return out


def _task(tid, prefs, n=1, downgrade=Downgrade.STRICT, cap=None):
    t0 = datetime(2026, 12, 3, 19, 30, tzinfo=CST)
    return GrabTask(
        task_id=tid,
        platform="mock",
        event_url="https://example.com/e",
        event_name="某脱口秀专场 · 杭州站",
        show_time=t0,
        onsale_time=t0,
        prefs=prefs,
        n_tickets=n,
        downgrade=downgrade,
        max_price_cap=cap,
    )


def _show(d):
    print(f"结果: {'✅ ' + d.reason if d.ok else '❌ ' + d.reason}")
    for line in d.log:
        print(f"   {line}")


def run() -> int:
    venue = _venue()
    inner = ZonePref(
        name="内场区",
        priority=1,
        section_keywords=("内场VIP", "内场A"),
        tier_keywords=("内场票",),
        is_inner=True,
        max_row=8,
    )

    print("=" * 62)
    print("场景 1：STRICT × 2 张连座 —— 内场优先，同排取中间")
    _show(select_seats(venue, _task("s1", [inner], n=2)))

    print("=" * 62)
    print("场景 2：STRICT，内场售罄 —— 宁缺毋滥，放弃")
    sold_out = [replace(c, available=not c.section.startswith("内场")) for c in venue]
    _show(select_seats(sold_out, _task("s2", [inner], n=1)))

    print("=" * 62)
    print("场景 3：TIER_ONLY 降级 —— 目标区售罄，但「内场票」档还剩内场B区")
    no_vip_a = [
        replace(c, available=not c.section.startswith(("内场VIP", "内场A")))
        for c in venue
    ]
    _show(select_seats(no_vip_a, _task("s3", [inner], n=2, downgrade=Downgrade.TIER_ONLY)))

    print("=" * 62)
    print("场景 4：ANY 保底 + 价格上限 200 —— 只买到看台前排中间")
    _show(select_seats(venue, _task("s4", [inner], n=2, downgrade=Downgrade.ANY, cap=200)))

    print("=" * 62)
    print("场景 5：单张 STRICT —— 第1排正中（VIP 区 6 号座，x_norm=0.0）")
    _show(select_seats(venue, _task("s5", [inner], n=1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
