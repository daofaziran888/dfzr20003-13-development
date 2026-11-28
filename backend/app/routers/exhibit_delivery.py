"""布展素材交付路由：预览视图、交付单、领图安装单、收件签收、修复补片与墙面核对。

业务判断全部下沉到 services/exhibit_delivery.py，路由层只负责参数装配和 HTTP 状态码。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import exhibit_delivery

router = APIRouter(prefix="/api/exhibit-delivery", tags=["布展素材交付"])


class DeliveryItemPayload(BaseModel):
    digitization_id: int
    用途: str
    展位: str = ""


class DeliveryNotePayload(BaseModel):
    plan_id: str
    items: list[DeliveryItemPayload] = Field(default_factory=list)


class InstallationPayload(BaseModel):
    plan_id: str
    slot: str
    purpose: str
    digitization_id: int
    requester: str = "现场布展员"


class ReceivePayload(BaseModel):
    receiver: str = "现场布展员"


def _require_ok(result: dict[str, Any]) -> dict[str, Any]:
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("message", "操作失败"))
    return result


@router.get("/exhibitions/{exhibition_id}/preview")
def get_preview(exhibition_id: int) -> dict[str, Any]:
    """布展素材预览视图：按许可和可展示尺寸核对可交付图版与两种布展安排。"""
    return _require_ok(exhibit_delivery.preview(exhibition_id))


@router.get("/exhibitions/{exhibition_id}/plans")
def get_plans(exhibition_id: int) -> dict[str, Any]:
    plans = exhibit_delivery.preview_plans(exhibition_id)
    return {"ok": True, "plans": plans}


@router.post("/exhibitions/{exhibition_id}/notes")
def create_note(exhibition_id: int, payload: DeliveryNotePayload) -> dict[str, Any]:
    """生成布展素材交付单；不达标条目随响应退回并注明阻断原因。"""
    items = [item.model_dump() for item in payload.items]
    result = exhibit_delivery.create_delivery_note(exhibition_id, payload.plan_id, items)
    return _require_ok(result)


@router.get("/exhibitions/{exhibition_id}/notes")
def list_notes(exhibition_id: int) -> dict[str, Any]:
    return {"ok": True, "items": exhibit_delivery.list_delivery_notes(exhibition_id)}


@router.post("/exhibitions/{exhibition_id}/installation-requests")
def request_installation(exhibition_id: int, payload: InstallationPayload) -> dict[str, Any]:
    """现场领图：缺展陈许可或尺寸不够、重复申请均拿不到安装单。"""
    result = exhibit_delivery.request_installation(
        exhibition_id=exhibition_id,
        plan_id=payload.plan_id,
        slot=payload.slot,
        purpose=payload.purpose,
        digitization_id=payload.digitization_id,
        requester=payload.requester,
    )
    return _require_ok(result)


@router.get("/exhibitions/{exhibition_id}/installation-requests")
def list_installation_requests(exhibition_id: int) -> dict[str, Any]:
    return {"ok": True, "items": exhibit_delivery.list_installation_requests(exhibition_id)}


@router.post("/installation-requests/{installation_id}/receive")
def receive_material(installation_id: int, payload: ReceivePayload) -> dict[str, Any]:
    """展位收件：实际图版、尺寸、展位与素材编号写入布展记录。"""
    return _require_ok(exhibit_delivery.receive_material(installation_id, payload.receiver))


@router.get("/exhibitions/{exhibition_id}/receive-records")
def list_receive_records(exhibition_id: int) -> dict[str, Any]:
    return {"ok": True, "items": exhibit_delivery.list_receive_records(exhibition_id)}


@router.post("/digitization/{digitization_id}/repair-complete")
def complete_repair(digitization_id: int) -> dict[str, Any]:
    """B 原片修复完成；补片须另开独立交付单。"""
    return _require_ok(exhibit_delivery.complete_repair(digitization_id))


@router.get("/exhibitions/{exhibition_id}/reconcile")
def reconcile_wall(exhibition_id: int, plan_id: str, slot: str) -> dict[str, Any]:
    """大墙板核对：采用哪张图，并复查该展位此前签收的图版与实际尺寸。"""
    return _require_ok(exhibit_delivery.reconcile_wall(exhibition_id, plan_id, slot))
