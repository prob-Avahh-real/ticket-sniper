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


def main(argv=None):
    p = argparse.ArgumentParser(prog="ticket-sniper", description="全球脱口秀/演出抢票工具（原型）")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="内场优先策略演示（合成场馆）")
    sub.add_parser("matrix", help="平台矩阵")
    pc = sub.add_parser("classify", help="URL → 平台识别")
    pc.add_argument("url")
    pp = sub.add_parser("plan", help="URL → 平台识别 + 抢票流程规划")
    pp.add_argument("url")
    args = p.parse_args(argv)
    return {
        "demo": _cmd_demo,
        "matrix": _cmd_matrix,
        "classify": _cmd_classify,
        "plan": _cmd_plan,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
