"""浏览器会话层（平台无关）。

M1 落地：持久 profile、限频 + 随机人类延迟、human_hook 协议（验证码/支付 → 人工）、
步骤日志（可诊断）。playwright 为可选依赖，延迟导入——没装时 core/classify 不受影响。

设计约束：
- 单账号单会话（红线），同一时间只跑一个 BrowserSession。
- 每个动作前 pace()：随机延迟，模拟人类节奏；开售瞬间等特殊时点由适配器配置决定是否缩短。
- human_hook：任何验证码/滑块/支付确认都不允许自动化绕行；无回调时退化为终端交互。
"""
from __future__ import annotations

import os
import random
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


@dataclass
class HumanAction:
    """一次需要人工介入的操作（滑块/验证码/支付确认/短信码）。"""

    action_id: str
    title: str
    detail: str = ""
    timeout_s: float = 300.0


@dataclass
class HumanOutcome:
    """人工介入的结果。ok=False 时 reason 说明（超时/取消/失败）。"""

    ok: bool
    reason: str = ""


HumanHook = Callable[[HumanAction], HumanOutcome]


class BrowserSession:
    """一个平台的浏览器会话。async context manager，随任务生命周期启停。"""

    def __init__(
        self,
        *,
        headless: bool = True,
        delay_range: tuple[float, float] = (0.4, 1.5),
        user_agent: str = DEFAULT_UA,
        locale: str = "zh-CN",
        profile_dir: Optional[str] = None,   # 持久 profile（登录态）
        human_hook: Optional[HumanHook] = None,
        goto_timeout_ms: int = 60_000,
    ) -> None:
        self.headless = headless
        self.delay_range = delay_range
        self.user_agent = user_agent
        self.locale = locale
        self.profile_dir = os.path.expanduser(profile_dir) if profile_dir else None
        self.human_hook = human_hook
        self.goto_timeout_ms = goto_timeout_ms
        self.log: list[dict] = []   # 步骤日志（可诊断）

        self._pw = None
        self._browser = None
        self._ctx = None
        self._page = None

    # ---- 生命周期 ----
    async def __aenter__(self) -> "BrowserSession":
        await self.start()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.stop()

    async def start(self) -> None:
        from playwright.async_api import async_playwright  # 延迟导入（可选依赖）

        self._pw = await async_playwright().start()
        if self.profile_dir:
            # 持久 profile：登录态跨会话保留（launch_persistent_context）
            os.makedirs(self.profile_dir, exist_ok=True)
            self._ctx = await self._pw.chromium.launch_persistent_context(
                self.profile_dir, headless=self.headless,
                user_agent=self.user_agent, locale=self.locale,
            )
        else:
            self._browser = await self._pw.chromium.launch(headless=self.headless)
            self._ctx = await self._browser.new_context(
                user_agent=self.user_agent, locale=self.locale,
            )
        self._page = await self._ctx.new_page()
        self._log("start", f"headless={self.headless} profile={self.profile_dir or 'temp'}")

    async def stop(self) -> None:
        try:
            if self._ctx is not None:
                await self._ctx.close()
            if self._browser is not None:
                await self._browser.close()
            if self._pw is not None:
                await self._pw.stop()
        except Exception:  # noqa: BLE001 关闭失败不掩盖主错误
            pass
        self._ctx = self._browser = self._pw = None
        self._log("stop", "closed")

    # ---- 动作原语 ----
    @property
    def page(self):
        if self._page is None:
            raise RuntimeError("BrowserSession 未启动（先 start() / async with）")
        return self._page

    async def pace(self, note: str = "", delay_range: Optional[tuple[float, float]] = None) -> None:
        """人类节奏延迟。开售瞬间等场景可传更短 range（由适配器显式决定，不禁默认可测）。"""
        lo, hi = delay_range or self.delay_range
        delay = random.uniform(lo, hi)
        self._log("pace", f"{delay:.2f}s {note}")
        await self.page.wait_for_timeout(int(delay * 1000))

    async def fetch(self, url: str, wait_ms: int = 3000, pace_first: bool = True):
        """导航到 URL 并等待渲染。返回 Page。"""
        if pace_first:
            await self.pace(note=f"before {url[:80]}")
        self._log("goto", url)
        await self.page.goto(url, wait_until="domcontentloaded", timeout=self.goto_timeout_ms)
        await self.page.wait_for_timeout(wait_ms)
        return self.page

    async def human(self, action: HumanAction) -> HumanOutcome:
        """请求人工介入。hook 未配置时退化为终端交互（人就在机器前）。"""
        self._log("human", f"{action.title}: {action.detail}")
        if self.human_hook is not None:
            return self.human_hook(action)
        print(
            f"\n[需人工操作] {action.title}\n  {action.detail}\n"
            f"  完成后按回车继续（超时 {action.timeout_s:.0f}s）",
            flush=True,
        )
        t0 = time.monotonic()
        try:
            input()
        except EOFError:
            return HumanOutcome(False, "stdin 关闭，无人工可用")
        if time.monotonic() - t0 > action.timeout_s:
            return HumanOutcome(False, f"人工操作超时（>{action.timeout_s:.0f}s）")
        return HumanOutcome(True)

    # ---- 日志 ----
    def _log(self, action: str, detail: str) -> None:
        self.log.append({"t": round(time.monotonic(), 2), "action": action, "detail": detail})

    def dump_log(self) -> str:
        return "\n".join(f"{e['t']:>7.2f}  {e['action']:8s} {e['detail']}" for e in self.log)


def cli_human_hook(no_prompt: bool = False) -> HumanHook:
    """CLI 场景的 human_hook：打印 + 等回车。no_prompt=True 直接判失败（无人值守模式）。"""
    def _hook(action: HumanAction) -> HumanOutcome:
        if no_prompt:
            return HumanOutcome(False, "无人值守模式（--no-prompt），需要人工的操作被拒绝")
        print(f"\n[需人工操作] {action.title}\n  {action.detail}", flush=True)
        try:
            input("完成后按回车继续... ")
        except EOFError:
            return HumanOutcome(False, "stdin 关闭，无人工可用")
        return HumanOutcome(True)

    return _hook


if __name__ == "__main__":  # pragma: no cover
    sys.exit("请通过 ticketsniper CLI 使用")
