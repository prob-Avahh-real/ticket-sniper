"""ticket-sniper：全球脱口秀/演出抢票工具（原型阶段）。

核心分层：
- core/    平台无关：领域模型、内场优先座位策略引擎、URL 平台识别
- platforms/ 平台适配器（每平台一个文件 + REGISTRY 注册一行）
- cli.py   CLI 入口（demo / matrix / classify / plan）

浏览器执行层（Playwright 会话、human_hook）在 M1 里程碑落地。
"""

__version__ = "0.1.0"
