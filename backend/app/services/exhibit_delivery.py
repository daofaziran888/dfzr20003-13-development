"""布展素材交付领域服务。

业务规则：
- 列入布展交付单的数字资源必须持有「该场展览」的展陈许可，许可按展览逐场核对；
- 可展示尺寸由分辨率推导，小展签、大墙板各有最低短边像素门槛，
  只够小展签的照片不得标记为可制作大幅墙面；
- 领图安装单按展位发放：缺展陈许可或尺寸不够拿不到安装单，
  同一展位同一用途已有有效安装单时重复申请（含两名布展员同时提交）一律驳回；
- 第一块小展签只依赖自身许可与尺寸，可独立安装；
- 修复补片走独立的交付单，历史签收的素材编号、实际尺寸与展位随布展记录长期可复查。
"""
from __future__ import annotations

import re
import threading
from datetime import datetime
from typing import Any

from app.store import store

# 短边像素门槛：低于门槛即视为尺寸不够，不得出对应用途的安装单。
LABEL_MIN_SHORT_EDGE = 800
WALL_MIN_SHORT_EDGE = 3000
# 可输出尺寸统一按 150ppi 折算毫米，仅用于交付单展示与签收核对。
PRINT_PPI = 150

PURPOSES = ("小展签", "大墙板")
_PURPOSE_MIN_EDGE = {
    "小展签": LABEL_MIN_SHORT_EDGE,
    "大墙板": WALL_MIN_SHORT_EDGE,
}

NOTES_TABLE = "exhibit_delivery_notes"
SHEETS_TABLE = "installation_sheets"
RECEIVES_TABLE = "exhibit_receive_records"

_RESOLUTION_RE = re.compile(r"(\d+)\s*[x×*X]\s*(\d+)")
# 领图出单在 FastAPI 线程池中可能并发，写操作需要串行化。
_issue_lock = threading.Lock()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _next_id(table: str) -> int:
    return max((int(row.get("id", 0)) for row in store.rows(table)), default=0) + 1


# ── 分辨率与可展示尺寸推导 ────────────────────────────────────────

def parse_resolution(spec: Any) -> tuple[int, int] | None:
    """把「3000x2000」「8000×6000」一类规格解析成 (宽, 高) 像素。"""
    if spec is None:
        return None
    match = _RESOLUTION_RE.search(str(spec))
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _print_size_mm(width_px: int, height_px: int) -> str:
    width_mm = round(width_px / PRINT_PPI * 25.4)
    height_mm = round(height_px / PRINT_PPI * 25.4)
    return f"{width_mm}mm×{height_mm}mm（{PRINT_PPI}ppi）"


def _resource_view(row: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_resolution(row.get("分辨率规格"))
    width, height = parsed or (0, 0)
    short_edge = min(width, height) if parsed else 0
    return {
        "数字化资源ID": row.get("id"),
        "登记编号": row.get("登记编号", ""),
        "资源名称": row.get("资源名称", row.get("资源类型", "")),
        "资源类型": row.get("资源类型", ""),
        "分辨率规格": row.get("分辨率规格", ""),
        "分辨率宽": width,
        "分辨率高": height,
        "短边像素": short_edge,
        "可展示尺寸": _print_size_mm(width, height) if parsed else "无法核对",
        "展陈许可展览": list(row.get("展陈许可展览") or []),
        "原片可用": bool(row.get("原片可用", False)),
        "授权状态": row.get("授权状态", ""),
        "status": row.get("status", ""),
    }


# ── 许可与用途资格核对 ────────────────────────────────────────────

def has_exhibition_license(row: dict[str, Any], exhibition_id: int) -> bool:
    return exhibition_id in [int(x) for x in (row.get("展陈许可展览") or [])]


def purpose_blockers(row: dict[str, Any], exhibition_id: int, purpose: str) -> list[str]:
    """返回阻止该资源用于某用途的全部原因；空列表表示可交付、可出安装单。"""
    blockers: list[str] = []
    if purpose not in PURPOSES:
        return [f"未知布展用途：{purpose}"]
    if row.get("status") != "已确认":
        blockers.append("数字资源尚未入库确认")
    if not has_exhibition_license(row, exhibition_id):
        blockers.append("缺少本场展览的展陈许可")
    if not row.get("原片可用", False):
        blockers.append("原片修复中，暂无可交付母版")
    parsed = parse_resolution(row.get("分辨率规格"))
    if parsed is None:
        blockers.append("分辨率规格无法核对")
    else:
        short_edge = min(parsed)
        min_edge = _PURPOSE_MIN_EDGE[purpose]
        if short_edge < min_edge:
            blockers.append(
                f"短边 {short_edge}px 低于{purpose}最低 {min_edge}px，不能制作{purpose}"
            )
    return blockers


def _find_resource(digitization_id: int) -> dict[str, Any] | None:
    return store.find("digitization", digitization_id)


def _find_exhibition(exhibition_id: int) -> dict[str, Any] | None:
    return store.find("exhibition", exhibition_id)


# ── 布展素材预览视图 ──────────────────────────────────────────────

def preview(exhibition_id: int) -> dict[str, Any]:
    """按展用数字资源的许可和可展示尺寸生成预览，供策展人核对可交付图版。"""
    exhibition = _find_exhibition(exhibition_id)
    if exhibition is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在"}

    resources = [_resource_view(row) for row in store.rows("digitization")]
    for view in resources:
        row = _find_resource(int(view["数字化资源ID"]))
        assert row is not None
        view["本场展陈许可"] = has_exhibition_license(row, exhibition_id)
        view["小展签阻断原因"] = purpose_blockers(row, exhibition_id, "小展签")
        view["大墙板阻断原因"] = purpose_blockers(row, exhibition_id, "大墙板")
        view["小展签可用"] = not view["小展签阻断原因"]
        view["大墙板可用"] = not view["大墙板阻断原因"]

    return {
        "ok": True,
        "展览": {
            "id": exhibition.get("id"),
            "展览主题": exhibition.get("展览主题"),
            "登记编号": exhibition.get("登记编号"),
            "展出地点": exhibition.get("展出地点"),
            "展期起止": exhibition.get("展期起止"),
        },
        "资源预览": resources,
        "方案预览": preview_plans(exhibition_id),
        "门槛": {
            "小展签最低短边像素": LABEL_MIN_SHORT_EDGE,
            "大墙板最低短边像素": WALL_MIN_SHORT_EDGE,
            "折算ppi": PRINT_PPI,
        },
    }


def preview_plans(exhibition_id: int) -> list[dict[str, Any]]:
    """同一展览的两种布展安排：逐展位标注当前能否落地。"""
    exhibition = _find_exhibition(exhibition_id)
    if exhibition is None:
        return []
    result: list[dict[str, Any]] = []
    for plan in exhibition.get("布展方案") or []:
        slot_views = []
        executable = True
        for slot in plan.get("展位", []):
            row = _find_resource(int(slot["建议资源"]))
            blockers = purpose_blockers(row, exhibition_id, slot["用途"]) if row else [
                f"建议资源 {slot['建议资源']} 不存在"
            ]
            slot_view = dict(slot)
            slot_view["阻断原因"] = blockers
            slot_view["可落地"] = not blockers
            if blockers:
                executable = False
            if row is not None:
                slot_view["资源名称"] = row.get("资源名称", row.get("资源类型", ""))
                slot_view["分辨率规格"] = row.get("分辨率规格", "")
            slot_views.append(slot_view)
        result.append({
            "方案编号": plan.get("方案编号"),
            "方案名称": plan.get("方案名称"),
            "可执行": executable,
            "展位": slot_views,
        })
    return result


# ── 布展素材交付单 ────────────────────────────────────────────────

def create_delivery_note(
    exhibition_id: int,
    plan_id: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """生成布展素材交付单；不达标的条目退回并注明原因，补片须重新调用本函数生成独立单号。"""
    exhibition = _find_exhibition(exhibition_id)
    if exhibition is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在"}
    plan = next(
        (p for p in exhibition.get("布展方案") or [] if p.get("方案编号") == plan_id),
        None,
    )
    if plan is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在方案 {plan_id}"}
    if not items:
        return {"ok": False, "message": "交付单至少需要一条布展素材"}

    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for item in items:
        digitization_id = int(item.get("digitization_id", 0))
        purpose = str(item.get("用途", "")).strip()
        slot = str(item.get("展位", "")).strip()
        row = _find_resource(digitization_id)
        if row is None:
            rejected.append({**item, "阻断原因": [f"数字资源 {digitization_id} 不存在"]})
            continue
        blockers = purpose_blockers(row, exhibition_id, purpose)
        if blockers:
            rejected.append({**item, "阻断原因": blockers})
            continue
        view = _resource_view(row)
        accepted.append({
            "数字化资源ID": digitization_id,
            "登记编号": view["登记编号"],
            "资源名称": view["资源名称"],
            "用途": purpose,
            "展位": slot,
            "分辨率规格": view["分辨率规格"],
            "可展示尺寸": view["可展示尺寸"],
            "签收状态": "待收件",
        })

    if not accepted:
        return {
            "ok": False,
            "message": "没有条目满足展陈许可与尺寸要求，交付单未生成",
            "rejected": rejected,
        }

    existing = [n for n in store.rows(NOTES_TABLE) if int(n.get("展览ID", 0)) == exhibition_id]
    batch = len(existing) + 1
    note_id = _next_id(NOTES_TABLE)
    note_no = f"DEL-{exhibition_id}-{batch:02d}"
    for seq, entry in enumerate(accepted, start=1):
        entry["素材编号"] = f"{note_no}-{seq:02d}"
    note = {
        "id": note_id,
        "单号": note_no,
        "展览ID": exhibition_id,
        "展览主题": exhibition.get("展览主题"),
        "方案编号": plan_id,
        "批次": batch,
        "状态": "待领取",
        "生成时间": _now(),
        "items": accepted,
    }
    store.rows(NOTES_TABLE).append(note)
    return {
        "ok": True,
        "message": f"交付单 {note_no} 已生成，收录 {len(accepted)} 条素材"
                   + (f"，退回 {len(rejected)} 条" if rejected else ""),
        "entry": note,
        "rejected": rejected,
    }


def list_delivery_notes(exhibition_id: int | None = None) -> list[dict[str, Any]]:
    rows = store.rows(NOTES_TABLE)
    if exhibition_id is not None:
        rows = [n for n in rows if int(n.get("展览ID", 0)) == exhibition_id]
    return rows


# ── 现场领图与安装单 ──────────────────────────────────────────────

def request_installation(
    exhibition_id: int,
    plan_id: str,
    slot: str,
    purpose: str,
    digitization_id: int,
    requester: str,
) -> dict[str, Any]:
    """现场领取素材并申请安装单；缺许可、尺寸不够或重复申请均不予出单。"""
    exhibition = _find_exhibition(exhibition_id)
    if exhibition is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在"}
    row = _find_resource(digitization_id)
    if row is None:
        return {"ok": False, "message": f"数字资源 {digitization_id} 不存在"}

    blockers = purpose_blockers(row, exhibition_id, purpose)
    if blockers:
        return {"ok": False, "message": "不予出具安装单：" + "；".join(blockers)}

    # 必须先列入该场展览的布展素材交付单，现场才能领取。
    note_item = None
    note_no = None
    for note in list_delivery_notes(exhibition_id):
        for entry in note.get("items", []):
            if int(entry.get("数字化资源ID", 0)) == digitization_id and entry.get("用途") == purpose:
                note_item = entry
                note_no = note.get("单号")
                break
        if note_item:
            break
    if note_item is None:
        return {"ok": False, "message": "该素材未列入本场展览的布展素材交付单，无法领取"}

    with _issue_lock:
        for sheet in store.rows(SHEETS_TABLE):
            if (
                int(sheet.get("展览ID", 0)) == exhibition_id
                and sheet.get("展位") == slot
                and sheet.get("用途") == purpose
                and sheet.get("状态") != "已作废"
            ):
                return {
                    "ok": False,
                    "message": f"展位 {slot} 的{purpose}安装单 {sheet['安装单号']} 已发放，"
                               f"重复领图请求驳回（素材编号 {sheet.get('素材编号')}）",
                }
        view = _resource_view(row)
        sheet_id = _next_id(SHEETS_TABLE)
        sheet_no = f"INS-{sheet_id:04d}"
        sheet = {
            "id": sheet_id,
            "安装单号": sheet_no,
            "展览ID": exhibition_id,
            "方案编号": plan_id,
            "交付单号": note_no,
            "素材编号": note_item["素材编号"],
            "展位": slot,
            "用途": purpose,
            "数字化资源ID": digitization_id,
            "登记编号": view["登记编号"],
            "资源名称": view["资源名称"],
            "分辨率规格": view["分辨率规格"],
            "可展示尺寸": view["可展示尺寸"],
            "领图人": requester,
            "状态": "待收件",
            "申请时间": _now(),
        }
        store.rows(SHEETS_TABLE).append(sheet)
    return {"ok": True, "message": f"安装单 {sheet_no} 已出具，请到展位 {slot} 签收", "entry": sheet}


def list_installation_requests(exhibition_id: int | None = None) -> list[dict[str, Any]]:
    rows = store.rows(SHEETS_TABLE)
    if exhibition_id is not None:
        rows = [s for s in rows if int(s.get("展览ID", 0)) == exhibition_id]
    return rows


# ── 现场收件签收与补片 ────────────────────────────────────────────

def receive_material(installation_id: int, receiver: str) -> dict[str, Any]:
    """展位收件：登记实际图版、尺寸与展位，素材编号随布展记录可复查。"""
    sheet = store.find(SHEETS_TABLE, installation_id)
    if sheet is None:
        return {"ok": False, "message": f"安装单 {installation_id} 不存在"}
    if sheet.get("状态") == "已收件":
        return {"ok": False, "message": f"安装单 {sheet['安装单号']} 已签收，不能重复收件"}

    sheet["状态"] = "已收件"
    sheet["签收人"] = receiver
    sheet["签收时间"] = _now()

    record = {
        "id": _next_id(RECEIVES_TABLE),
        "安装单号": sheet["安装单号"],
        "交付单号": sheet["交付单号"],
        "素材编号": sheet["素材编号"],
        "展览ID": sheet["展览ID"],
        "展位": sheet["展位"],
        "用途": sheet["用途"],
        "数字化资源ID": sheet["数字化资源ID"],
        "登记编号": sheet["登记编号"],
        "资源名称": sheet["资源名称"],
        "实际尺寸": sheet["可展示尺寸"],
        "分辨率规格": sheet["分辨率规格"],
        "签收人": receiver,
        "签收时间": sheet["签收时间"],
    }
    store.rows(RECEIVES_TABLE).append(record)

    # 回写交付单条目状态，并汇总整单领取进度。
    for note in store.rows(NOTES_TABLE):
        if note.get("单号") != sheet["交付单号"]:
            continue
        for entry in note.get("items", []):
            if entry.get("素材编号") == sheet["素材编号"]:
                entry["签收状态"] = "已收件"
        states = [e.get("签收状态") for e in note.get("items", [])]
        note["状态"] = "已领取" if all(s == "已收件" for s in states) else "部分领取"

    return {"ok": True, "message": f"素材 {sheet['素材编号']} 已在展位 {sheet['展位']} 签收", "entry": record}


def list_receive_records(exhibition_id: int | None = None) -> list[dict[str, Any]]:
    rows = store.rows(RECEIVES_TABLE)
    if exhibition_id is not None:
        rows = [r for r in rows if int(r.get("展览ID", 0)) == exhibition_id]
    return rows


def complete_repair(digitization_id: int) -> dict[str, Any]:
    """修复完成：原片恢复可交付；后续补片须另开独立交付单，不覆盖历史交付记录。"""
    row = _find_resource(digitization_id)
    if row is None:
        return {"ok": False, "message": f"数字资源 {digitization_id} 不存在"}
    row["原片可用"] = True
    row["授权状态"] = "齐全"
    history = row.setdefault("修复记录", [])
    history.append({"时间": _now(), "说明": "原片修复完成，恢复可交付"})
    return {"ok": True, "message": f"{row.get('资源名称', row.get('登记编号'))} 原片已补齐", "entry": _resource_view(row)}


# ── 墙面核对：采用哪张图 + 历史签收复查 ──────────────────────────

def reconcile_wall(exhibition_id: int, plan_id: str, slot: str) -> dict[str, Any]:
    """大墙板核对：候选图资格、建议采用图，以及该展位此前签收的图版与实际尺寸。"""
    exhibition = _find_exhibition(exhibition_id)
    if exhibition is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在"}
    plan = next((p for p in exhibition.get("布展方案") or [] if p.get("方案编号") == plan_id), None)
    if plan is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在方案 {plan_id}"}
    slot_plan = next((s for s in plan.get("展位", []) if s.get("展位") == slot), None)
    if slot_plan is None:
        return {"ok": False, "message": f"方案 {plan_id} 不存在展位 {slot}"}

    candidates = []
    for row in store.rows("digitization"):
        blockers = purpose_blockers(row, exhibition_id, "大墙板")
        view = _resource_view(row)
        view["大墙板阻断原因"] = blockers
        view["当前可上墙"] = not blockers
        view["预先核准备选"] = bool(row.get("预先核准备选", False))
        candidates.append(view)

    eligible = [c for c in candidates if c["当前可上墙"]]
    suggested = None
    suggested_id = int(slot_plan.get("建议资源", 0))
    if any(int(c["数字化资源ID"]) == suggested_id for c in eligible):
        suggested = next(c for c in eligible if int(c["数字化资源ID"]) == suggested_id)
    elif eligible:
        approved = [c for c in eligible if c["预先核准备选"]]
        suggested = approved[0] if approved else eligible[0]

    slot_sheets = [
        s for s in store.rows(SHEETS_TABLE)
        if int(s.get("展览ID", 0)) == exhibition_id and s.get("展位") == slot
    ]
    slot_receives = [
        r for r in store.rows(RECEIVES_TABLE)
        if int(r.get("展览ID", 0)) == exhibition_id and r.get("展位") == slot
    ]
    return {
        "ok": True,
        "展位": slot,
        "用途": slot_plan.get("用途"),
        "原建议资源ID": suggested_id,
        "建议采用": suggested,
        "候选图版": candidates,
        "该展位安装单": slot_sheets,
        "该展位签收记录": slot_receives,
    }
