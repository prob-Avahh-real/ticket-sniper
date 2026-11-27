"""ticket-sniper CLI。

原型阶段提供：demo（策略演示）、matrix（平台矩阵）、classify（平台识别）、plan（流程规划）。
"""
from __future__ import annotations

import argparse
import sys


def _cmd_matrix(_args):
    from .platforms import REGISTRY

    print("平台矩阵（选择器为占位配置，需 M1/M2 实测校准）")
    for name, ad in REGISTRY.items():
        d = ad.describe()
        print(
            f"  {name:14s} | {d['display_name']:22s} | {','.join(d['regions']):14s} | "
            f"{d['default_kind']:10s} | 风控: {', '.join(d['anti_bot'])}"
        )


def _cmd_classify(args):
    from .core.classify import classify

    c = classify(args.url)
    if c.ok:
        assert c.platform and c.kind
        print(f"{c.platform} ({c.kind.value}) — {c.reason}")
    else:
        print(c.reason)
        sys.exit(1)


def _cmd_plan(args):
    from datetime import datetime, timedelta, timezone

    from .core.classify import classify
    from .core.models import EventSnapshot, GrabTask, ZonePref
    from .platforms import REGISTRY

    c = classify(args.url)
    if not c.ok:
        print(c.reason)
        sys.exit(1)
    assert c.platform and c.kind
    snap = EventSnapshot(
        url=args.url, platform=c.platform, kind=c.kind,
        title="(占位)", status="PRESALE", has_seatmap=False,
    )
    t0 = datetime.now(timezone(timedelta(hours=8)))
    task = GrabTask(
        task_id="plan-demo", platform=c.platform, event_url=args.url,
        event_name="(占位)", show_time=t0, onsale_time=t0,
        prefs=[ZonePref(name="内场区", priority=1,
                        section_keywords=("内场",), tier_keywords=("内场票",),
                        is_inner=True)],
    )
    adapter = REGISTRY[c.platform]
    print(f"平台: {adapter.display_name} | kind: {adapter.classify_kind(snap).value}")
    for st in adapter.plan(task, snap):
        hook = "（人确认）" if st.human_hook else ""
        print(f"  [{st.when}] {st.name}: {st.action}{hook}")


def _cmd_demo(_args):
    from .demo import run

    sys.exit(run())


_STATUS_CN = {
    "ON_SALE": "在售",
    "SOLD_OUT": "售罄",
    "PRESALE": "预售",
    "NOT_ON_SALE": "未开售",
    "NOT_FOUND": "页面不存在/已下架",
}


def _snapshot_summary(snap) -> str:
    lines = [
        f"平台: {snap.platform} | kind: {snap.kind.value}",
        f"标题: {snap.title or '(空)'}",
        f"状态: {snap.status}（{_STATUS_CN.get(snap.status, '未知')}）",
    ]
    r = snap.raw
    if r.get("status_source"):
        lines.append(f"状态依据: {r['status_source']}")
    if snap.onsale_time:
        lines.append(f"开售: {snap.onsale_time:%Y-%m-%d %H:%M} ({snap.onsale_time.tzinfo})")
    extras = []
    if r.get("price_range"):
        extras.append(f"价格: {r['price_range']}")
    if r.get("purchase_limitation") is not None:
        extras.append(f"限购: {r['purchase_limitation']} 张/单")
    if r.get("need_real_name") is not None:
        extras.append(f"实名: {'是' if r['need_real_name'] else '否'}")
    if extras:
        lines.append(" | ".join(extras))
    lines.append(f"票档 ({len(snap.tiers)}):")
    for t in snap.tiers:
        note = t.get("note") or "在售"
        name = t.get("name", "(无名)")
        price = t.get("price")
        price_txt = ""
        if price is not None and f"{price:.0f}" != name:
            price_txt = f" ¥{price:.0f}"
        lines.append(f"  [{note}]{price_txt} {name}")
    lines.append(f"选座图: {'有' if snap.has_seatmap else '无'}")
    for w in r.get("warnings", []):
        lines.append(f"[警告] {w}")
    return "\n".join(lines)


def _print_snapshot(snap) -> None:
    print(_snapshot_summary(snap))


async def _observe(args) -> int:
    from .browser import BrowserSession, cli_human_hook
    from .core.classify import classify
    from .platforms import REGISTRY

    c = classify(args.url)
    if not c.ok:
        print(c.reason)
        return 1
    assert c.platform and c.kind
    adapter = REGISTRY[c.platform]
    profile_dir = adapter.selectors.get("profile_dir")
    async with BrowserSession(
        headless=not args.headed,
        profile_dir=profile_dir,
        human_hook=cli_human_hook(args.no_prompt),
    ) as session:
        snap = await adapter.collect(session, args.url)
        print("—— 浏览器步骤日志 ——", file=sys.stderr)
        print(session.dump_log(), file=sys.stderr)
    if args.json:
        import json
        from dataclasses import asdict

        print(json.dumps(asdict(snap), ensure_ascii=False, indent=2, default=str))
    else:
        _print_snapshot(snap)
    if args.notify:
        from .notify import default_notifier

        r = default_notifier().send(
            f"ticket-sniper 观察: {snap.title[:24] or snap.platform}",
            _snapshot_summary(snap),
        )
        if not r.ok:
            print(f"[通知失败] {r.reason}")
    return 0


def _cmd_observe(args):
    import asyncio

    return asyncio.run(_observe(args))


async def _watch(args) -> int:
    from .browser import BrowserSession, cli_human_hook
    from .core.classify import classify
    from .platforms import REGISTRY
    from .watcher import WatchConfig, watch

    c = classify(args.url)
    if not c.ok:
        print(c.reason)
        return 1
    assert c.platform and c.kind
    adapter = REGISTRY[c.platform]
    profile_dir = adapter.selectors.get("profile_dir")
    cfg = WatchConfig(
        interval_s=args.interval,
        pre_window_s=args.pre_window,
        max_wait_s=args.max_wait * 60 if args.max_wait else None,
    )
    print(f"监听开始: {args.url}（Ctrl-C 退出）")

    async def on_event(msg: str, snap) -> None:
        print(f"\n>>> {msg}")
        print(_snapshot_summary(snap))
        if args.notify:
            from .notify import default_notifier

            r = default_notifier().send(
                f"ticket-sniper {msg.split(':')[0]}: {snap.title[:20] or snap.platform}",
                f"{msg}\n\n{_snapshot_summary(snap)}",
            )
            if not r.ok:
                print(f"[通知失败] {r.reason}")

    async with BrowserSession(
        headless=not args.headed,
        profile_dir=profile_dir,
        human_hook=cli_human_hook(args.no_prompt),
    ) as session:
        async def collect():
            return await adapter.collect(session, args.url)

        try:
            final = await watch(collect, cfg=cfg, on_event=on_event)
        except KeyboardInterrupt:
            print("\n监听已停止（人工取消）")
            return 0
    if final.status == "ON_SALE":
        return 0
    print(f"\n达到最大监听时长，当前状态: {final.status}")
    return 0


def _cmd_watch(args):
    import asyncio

    return asyncio.run(_watch(args))


def main(argv=None):
    p = argparse.ArgumentParser(prog="ticket-sniper", description="全球脱口秀/演出抢票工具（原型）")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="内场优先策略演示（合成场馆）")
    sub.add_parser("matrix", help="平台矩阵")
    pc = sub.add_parser("classify", help="URL → 平台识别")
    pc.add_argument("url")
    pp = sub.add_parser("plan", help="URL → 平台识别 + 抢票流程规划")
    pp.add_argument("url")
    po = sub.add_parser("observe", help="真实浏览器观察演出页（M1，Playwright）")
    po.add_argument("url")
    po.add_argument("--headed", action="store_true", help="有头模式（观察浏览器行为）")
    po.add_argument("--json", action="store_true", help="输出完整快照 JSON")
    po.add_argument("--no-prompt", action="store_true", help="无人值守：人工操作一律拒绝")
    po.add_argument("--notify", action="store_true", help="通过系统通知发送观察摘要")
    pw = sub.add_parser("watch", help="开售监听：状态变化/开售即通知，人工接管下单")
    pw.add_argument("url")
    pw.add_argument("--interval", type=float, default=60.0, help="常规轮询间隔秒（默认 60）")
    pw.add_argument("--pre-window", type=float, default=10.0, help="开售前进入高频轮询的提前秒数（默认 10）")
    pw.add_argument("--max-wait", type=float, default=60.0, help="最大监听分钟（默认 60；0=不限）")
    pw.add_argument("--notify", action="store_true", help="状态变化/开售时发送系统通知")
    pw.add_argument("--headed", action="store_true", help="有头模式")
    pw.add_argument("--no-prompt", action="store_true", help="无人值守：人工操作一律拒绝")
    args = p.parse_args(argv)
    return {
        "demo": _cmd_demo,
        "matrix": _cmd_matrix,
        "classify": _cmd_classify,
        "plan": _cmd_plan,
        "observe": _cmd_observe,
        "watch": _cmd_watch,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
