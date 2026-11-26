"""适配器契约：collect → classify_kind → transform → apply。

新增平台只需三步（核心循环不动）：
1. platforms/ 下新建一个适配器文件（url_patterns + selectors 配置 + 画像）
2. platforms/__init__.py 的 REGISTRY 注册一行
3. 测试里加一条 URL 分类用例

执行流程（_queue_steps / _seatmap_steps / _tier_steps / _ballot_steps）由
kind 分流共享，不按平台复制粘贴。选择器全部走 self.selectors 配置，
平台改版只改配置 + 更新 notes 里的校准日期。
"""
from __future__ import annotations

import re
from abc import ABC
from dataclasses import dataclass
from typing import Any

from ..core.models import EventSnapshot, GrabTask, SeatKind


class AdapterError(Exception):
    """适配器可诊断错误（禁止静默失败后伪装成功）。"""


@dataclass
class FlowStep:
    """抢票流程中的一步（原型阶段记录意图，浏览器执行在 M1 落地）。"""

    name: str
    when: str            # 触发条件（如「开售前 15–30 分钟」）
    action: str          # 动作说明
    human_hook: bool = False   # True = 需要人（验证码/支付确认）


class PlatformAdapter(ABC):
    name: str = ""
    display_name: str = ""
    regions: tuple[str, ...] = ()
    default_kind: SeatKind = SeatKind.TIER_ONLY
    url_patterns: tuple[re.Pattern, ...] = ()
    selectors: dict[str, Any] = {}          # 选择器全配置化（改版只改配置）
    known_anti_bot: tuple[str, ...] = ()    # 平台风控手段（文档性标注）
    notes: str = ""                          # 调研备注（含日期）

    def match(self, url: str) -> bool:
        return any(p.search(url) for p in self.url_patterns)

    def classify_kind(self, snapshot: EventSnapshot) -> SeatKind:
        """默认按平台种类；TIER_ONLY 平台若场次有座位图则升级为 SEATMAP。"""
        if snapshot.has_seatmap and self.default_kind in (SeatKind.TIER_ONLY, SeatKind.SEATMAP):
            return SeatKind.SEATMAP
        return self.default_kind

    def describe(self) -> dict:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "regions": self.regions,
            "default_kind": self.default_kind.value,
            "anti_bot": self.known_anti_bot,
            "notes": self.notes,
        }

    # ---- 原型阶段：流程规划（不做真实请求）----
    def plan(self, task: GrabTask, snapshot: EventSnapshot) -> list[FlowStep]:
        """生成抢票步骤清单。kind 分流 → 通用流程，不按平台特判。"""
        steps = [
            FlowStep(
                "collect", "任务创建",
                f"观察 {task.event_url}（演出/开售时间/票档/座位图）",
            )
        ]
        kind = self.classify_kind(snapshot)
        if kind == SeatKind.QUEUE:
            steps += self._queue_steps(task)
            steps += self._seatmap_steps(task)
        elif kind == SeatKind.SEATMAP:
            steps += self._seatmap_steps(task)
        elif kind == SeatKind.BALLOT:
            steps += self._ballot_steps(task)
        else:
            steps += self._tier_steps(task)
        steps.append(
            FlowStep(
                "apply", "订单确认",
                "自动提交订单 / 按配置等待人工确认",
                human_hook=self.selectors.get("confirm_requires_human", True),
            )
        )
        return steps

    def _queue_steps(self, task: GrabTask) -> list[FlowStep]:
        return [
            FlowStep(
                "queue_join", "开售前 15–30 分钟",
                "加入等候室（queue-it 等）；页面会自动刷新，禁止手动刷新（会被判 bot）",
            ),
            FlowStep("queue_wait", "进入队列", "等待进入；队列无法跳过（官方文档确认）"),
        ]

    def _seatmap_steps(self, task: GrabTask) -> list[FlowStep]:
        return [
            FlowStep("prefill", "开售前", "登录会话 + 观演人/支付信息预填"),
            FlowStep(
                "select", "开售后",
                "打开座位图，解析候选座位后按内场策略选座（seats.select_seats）",
            ),
            FlowStep("lock", "选座后", "锁座并进入订单确认（锁座超时按平台配置重试）"),
        ]

    def _tier_steps(self, task: GrabTask) -> list[FlowStep]:
        return [
            FlowStep("prefill", "开售前", "登录会话 + 观演人/支付信息预填"),
            FlowStep(
                "tier_click", "开售瞬间",
                "倒计时归零即点票档 + 数量（NTP 校时），不选座、座位由平台分配",
            ),
            FlowStep("submit", "创建订单", "立即提交（票档模式无选座环节）"),
        ]

    def _ballot_steps(self, task: GrabTask) -> list[FlowStep]:
        return [
            FlowStep("join_waitlist", "开售前后", "加入候补/抽签（ballot 制无「抢」的路径）"),
            FlowStep("watch_offer", "候补期间", "监听 offer 通知；拿到资格后立即确认下单"),
        ]
