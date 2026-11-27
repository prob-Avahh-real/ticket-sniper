"""通知后端（M1：状态变化 → 人工可感知）。

协议：Notifier.send(title, body) -> NotifyResult(ok, reason)。
- MacNotifier：macOS 系统通知（osascript），本机可用，零依赖。
- ServerChanNotifier：微信推送（Server酱 SENDKEY，环境变量 SERVERCHAN_SENDKEY）。
  无 key 时 ok=False 且 reason 说明「未配置」，不伪装成功。
- 多后端聚合：一个失败不影响其他；全部失败时整体 ok=False（可观测）。

安全：SENDKEY 只从环境变量读取，绝不落盘进仓库/日志。
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class NotifyResult:
    ok: bool
    reason: str = ""


class Notifier(Protocol):
    name: str

    def send(self, title: str, body: str) -> NotifyResult: ...


def _notification_script(title: str, body: str) -> str:
    """构造单行 osascript 通知脚本（AppleScript 字符串字面量不允许裸换行/裸引号）。"""
    def _esc(s: str) -> str:
        return s.replace("\n", " ").replace("\r", " ").replace('"', '\\"')

    return f'display notification "{_esc(body)}" with title "{_esc(title)}"'


class MacNotifier:
    """macOS 系统通知。osascript 失败带 reason（stderr 截断）。"""

    name = "mac"

    def send(self, title: str, body: str) -> NotifyResult:
        try:
            proc = subprocess.run(
                ["osascript", "-e", _notification_script(title, body)],
                capture_output=True, timeout=10,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return NotifyResult(False, f"osascript 调用失败: {e}")
        if proc.returncode != 0:
            return NotifyResult(False, f"osascript 退出码 {proc.returncode}: {proc.stderr.decode()[:120]}")
        return NotifyResult(True)


class ServerChanNotifier:
    """微信推送（Server酱）。SENDKEY 走环境变量 SERVERCHAN_SENDKEY。"""

    name = "serverchan"

    def send(self, title: str, body: str) -> NotifyResult:
        sendkey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
        if not sendkey:
            return NotifyResult(False, "未配置 SERVERCHAN_SENDKEY 环境变量")
        import urllib.parse
        import urllib.request

        url = f"https://sctapi.ftqq.com/{sendkey}.send"
        data = urllib.parse.urlencode({"title": title, "desp": body}).encode()
        try:
            with urllib.request.urlopen(url, data=data, timeout=15) as resp:
                if resp.status == 200:
                    return NotifyResult(True)
                return NotifyResult(False, f"HTTP {resp.status}")
        except Exception as e:  # noqa: BLE001 网络/服务失败统一带 reason
            return NotifyResult(False, f"请求失败: {e}")


@dataclass
class CompositeNotifier:
    name = "composite"
    backends: list[Notifier] = field(default_factory=list)

    def send(self, title: str, body: str) -> NotifyResult:
        results = []
        for b in self.backends:
            try:
                results.append(b.send(title, body))
            except Exception as e:  # noqa: BLE001 单后端异常不拖垮整体
                results.append(NotifyResult(False, f"{b.name} 异常: {e}"))
        ok_all = all(r.ok for r in results)
        if ok_all and results:
            return NotifyResult(True, f"{len(results)} 个后端全部送达")
        reasons = "; ".join(f"{b.name}: {r.reason}" for b, r in zip(self.backends, results))
        return NotifyResult(ok_all, reasons)


def default_notifier() -> Notifier:
    """本机通知器：macOS 通知 + （配置了 key 才启用）Server酱。"""
    backends: list[Notifier] = [MacNotifier()]
    if os.environ.get("SERVERCHAN_SENDKEY"):
        backends.append(ServerChanNotifier())
    return CompositeNotifier(backends)
