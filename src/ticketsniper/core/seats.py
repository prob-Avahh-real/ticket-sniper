"""内场优先座位策略引擎（纯逻辑、无依赖、平台无关）。

规则全部由配置表达，不按平台/场馆特判：
- ZonePref.priority 决定区域优先级（1 最想要）
- max_row / max_price 上限
- center_bias：同排优先靠近舞台中线（x_norm 越小越近中线）
- n > 1 时要求同排相邻连座（座位号连续）
- 降级链 STRICT → TIER_ONLY → ANY 由任务配置

输入候选座位列表，输出 SeatDecision（含完整决策日志，失败必带 reason）。
"""
from __future__ import annotations

from .models import Downgrade, GrabTask, SeatCandidate, SeatDecision, ZonePref


def _seat_num(seat: str) -> float:
    """座位号排序键：纯数字直接解析；「3A」「A12」之类返回 inf（视为不连续）。"""
    try:
        return float(seat)
    except ValueError:
        return float("inf")


def _matches_zone(c: SeatCandidate, z: ZonePref) -> bool:
    if not c.available:
        return False
    if z.max_price is not None and c.price > z.max_price:
        return False
    if z.max_row is not None and c.row > z.max_row:
        return False
    if z.section_keywords and not any(k in c.section for k in z.section_keywords):
        return False
    if z.tier_keywords and not any(
        k in c.tier_name or k in c.tier_id for k in z.tier_keywords
    ):
        return False
    return True


def _score(c: SeatCandidate, center_bias: bool = True) -> float:
    """排数优先（每往后一排 -10），中间偏好（±20 内）。"""
    s = -c.row * 10.0
    if center_bias:
        s += (1.0 - abs(c.x_norm)) * 20.0
    return s


def _contiguous_run(
    pool: list[SeatCandidate], n: int, center_bias: bool = True
) -> list[SeatCandidate] | None:
    """从池中找 n 个同排相邻座位，返回总分最高的一组；n<=1 取最高分单座。"""
    if not pool:
        return None
    if n <= 1:
        return [max(pool, key=lambda c: _score(c, center_bias))]
    by_row: dict[tuple[str, int], list[SeatCandidate]] = {}
    for c in pool:
        by_row.setdefault((c.section, c.row), []).append(c)
    best: list[SeatCandidate] | None = None
    best_total = float("-inf")
    for row_seats in by_row.values():
        row_seats.sort(key=lambda c: _seat_num(c.seat))
        for i in range(len(row_seats) - n + 1):
            window = row_seats[i : i + n]
            nums = [_seat_num(c.seat) for c in window]
            if any(v == float("inf") for v in nums):
                continue
            if all(nums[j + 1] - nums[j] == 1 for j in range(n - 1)):
                total = sum(_score(c, center_bias) for c in window)
                if total > best_total:
                    best_total, best = total, window
    return best


def _decide(picks, zone_name: str, dec: SeatDecision) -> bool:
    if not picks:
        return False
    dec.ok, dec.zone = True, zone_name
    dec.picks = picks
    first = picks[0]
    seat_txt = f" {picks[0].seat}–{picks[-1].seat}座" if len(picks) > 1 else f" {first.seat}座"
    dec.reason = f"{zone_name} {first.section} 第{first.row}排{seat_txt}"
    dec.log.append(f"✅ {dec.reason}")
    return True


def select_seats(candidates: list[SeatCandidate], task: GrabTask) -> SeatDecision:
    """按任务配置选座：目标区（按优先级）→ 降级链。"""
    dec = SeatDecision(ok=False, reason="")
    pool_all = [c for c in candidates if c.available]
    if task.max_price_cap is not None:
        pool_all = [c for c in pool_all if c.price <= task.max_price_cap]

    prefs = sorted(task.prefs, key=lambda z: z.priority)

    if prefs:
        for z in prefs:
            pool = [c for c in pool_all if _matches_zone(c, z)]
            dec.log.append(f"[{z.name}] 候选 {len(pool)} 席")
            pool.sort(key=lambda c: _score(c, z.center_bias), reverse=True)
            if _decide(_contiguous_run(pool, task.n_tickets, z.center_bias), z.name, dec):
                return dec
    elif task.downgrade == Downgrade.STRICT:
        dec.reason = "未配置目标区域，策略 STRICT：放弃本次"
        dec.log.append(dec.reason)
        return dec

    if task.downgrade == Downgrade.STRICT:
        dec.reason = "目标区域无票，策略 STRICT：放弃本次"
        dec.log.append(dec.reason)
        return dec

    if task.downgrade == Downgrade.TIER_ONLY:
        tiers = {k for z in prefs for k in z.tier_keywords}
        if tiers:
            pool = [
                c
                for c in pool_all
                if any(k in c.tier_name or k in c.tier_id for k in tiers)
            ]
            dec.log.append(f"TIER_ONLY 降级：同票档候选 {len(pool)} 席")
            pool.sort(key=lambda c: _score(c), reverse=True)
            if _decide(_contiguous_run(pool, task.n_tickets), "同票档保底", dec):
                return dec
            dec.log.append("同票档内也无票，继续降级")

    pool = sorted(pool_all, key=lambda c: _score(c), reverse=True)
    if _decide(_contiguous_run(pool, task.n_tickets), "任意保底", dec):
        return dec
    dec.reason = f"无可用座位（候选 {len(pool_all)} 席）"
    dec.log.append(dec.reason)
    return dec
