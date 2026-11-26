"""平台识别：URL → 适配器（kind 分流入口）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .models import SeatKind


@dataclass
class Classification:
    platform: Optional[str]
    kind: Optional[SeatKind]
    reason: str

    @property
    def ok(self) -> bool:
        return self.platform is not None


_registry = None


def classify(url: str) -> Classification:
    global _registry
    if _registry is None:  # 延迟导入，避免 core ↔ platforms 循环
        from ..platforms import REGISTRY

        _registry = REGISTRY
    for name, adapter in _registry.items():
        if adapter.match(url):
            return Classification(
                name, adapter.default_kind, f"命中 {adapter.display_name} 规则"
            )
    return Classification(None, None, f"未识别平台：{url}（短链/重定向需先解析）")
