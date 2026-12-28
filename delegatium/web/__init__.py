"""只读看板：GET / 与 GET /healthz，任何 POST 返回 405。"""

from .app import App, render_index, render_health

__all__ = ["App", "render_index", "render_health"]
