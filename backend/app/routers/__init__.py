"""业务路由汇总：固定路径（cross、布展交付）先注册，避免被 /api/{module} 动态路径抢先匹配。"""
from __future__ import annotations

from app.routers import resource, cross_module, exhibit_delivery

ROUTERS = [cross_module, exhibit_delivery, resource]
