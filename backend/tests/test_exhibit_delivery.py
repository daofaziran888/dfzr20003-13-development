"""布展素材交付业务测试：许可与尺寸核对、交付单、领图安装单、收件签收、修复补片与墙面核对。

数据对应需求叙事：
- A图（id=4）：小展签，许可/尺寸/原片齐全，第一块小展签可独立安装；
- B图（id=5）：大墙板授权齐全但原片修复中；
- C图（id=6）：预先核准的大墙板备选，内容与 B 不同，立即可用；
- D图（id=7）：仅够小展签的低分辨率照片，不得标记为可制作大幅墙面；
- E图（id=8）：尺寸足够但缺少本场展览（id=1）的展陈许可。
"""
from __future__ import annotations

import threading

import pytest
from fastapi import HTTPException

from app.routers import exhibit_delivery as router
from app.services import exhibit_delivery as ed
from app.store import store

EXHIBITION_ID = 1


def _sheets():
    return store.rows("installation_sheets")


def _notes():
    return store.rows("exhibit_delivery_notes")


def _receives():
    return store.rows("exhibit_receive_records")


@pytest.fixture(autouse=True)
def reset_delivery_tables():
    """每个用例从空交付台账开始，并把 B 图复位为修复中，保证用例彼此独立。"""
    _notes().clear()
    _sheets().clear()
    _receives().clear()
    b = store.find("digitization", 5)
    b["原片可用"] = False
    b["授权状态"] = "齐全"
    yield
    _notes().clear()
    _sheets().clear()
    _receives().clear()
    b["原片可用"] = False


class TestPreviewAndEligibility:
    def test_preview_flags_license_and_size(self):
        result = ed.preview(EXHIBITION_ID)
        assert result["ok"] is True
        views = {int(v["数字化资源ID"]): v for v in result["资源预览"]}

        # A 图小展签可用；B 图原片修复中，大墙板暂不可用；C 图大墙板立即可用。
        assert views[4]["小展签可用"] is True
        assert views[5]["大墙板可用"] is False
        assert any("原片修复中" in reason for reason in views[5]["大墙板阻断原因"])
        assert views[6]["大墙板可用"] is True

        # D 图只够小展签，绝不能标记为可制作大幅墙面。
        assert views[7]["小展签可用"] is True
        assert views[7]["大墙板可用"] is False
        assert any("不能制作大墙板" in reason for reason in views[7]["大墙板阻断原因"])

        # E 图无本场展陈许可，两种用途都不可用。
        assert views[8]["本场展陈许可"] is False
        assert views[8]["小展签可用"] is False
        assert views[8]["大墙板可用"] is False
        assert any("展陈许可" in reason for reason in views[8]["大墙板阻断原因"])

    def test_two_plans_p1_blocked_p2_executable(self):
        plans = ed.preview_plans(EXHIBITION_ID)
        assert len(plans) == 2
        by_id = {p["方案编号"]: p for p in plans}
        # 方案一依赖修复中的 B 图，不可执行；方案二使用 C 图，可执行。
        assert by_id["P1"]["可执行"] is False
        assert by_id["P2"]["可执行"] is True

    def test_preview_unknown_exhibition(self):
        assert ed.preview(999)["ok"] is False


class TestDeliveryNote:
    def test_note_accepts_qualified_and_rejects_ineligible(self):
        result = ed.create_delivery_note(
            EXHIBITION_ID,
            "P2",
            [
                {"digitization_id": 4, "用途": "小展签", "展位": "W1"},
                {"digitization_id": 6, "用途": "大墙板", "展位": "W2"},
                {"digitization_id": 7, "用途": "大墙板", "展位": "W3"},  # 尺寸不够
                {"digitization_id": 8, "用途": "大墙板", "展位": "W4"},  # 缺许可
            ],
        )
        assert result["ok"] is True
        note = result["entry"]
        assert note["单号"].startswith("DEL-1-")
        assert len(note["items"]) == 2
        rejected_ids = {int(r["digitization_id"]) for r in result["rejected"]}
        assert rejected_ids == {7, 8}
        # 交付单条目带可复查的素材编号与可展示尺寸。
        assert all(item["素材编号"].startswith(note["单号"]) for item in note["items"])
        assert all("mm" in item["可展示尺寸"] for item in note["items"])

    def test_note_requires_exhibition_license(self):
        result = ed.create_delivery_note(
            EXHIBITION_ID, "P2",
            [{"digitization_id": 8, "用途": "大墙板", "展位": "W2"}],
        )
        assert result["ok"] is False
        assert "没有条目满足" in result["message"]

    def test_note_repairs_b_get_rejected_before_repair(self):
        result = ed.create_delivery_note(
            EXHIBITION_ID, "P1",
            [{"digitization_id": 5, "用途": "大墙板", "展位": "W2"}],
        )
        assert result["ok"] is False


class TestInstallationRequests:
    @pytest.fixture()
    def p2_note(self):
        result = ed.create_delivery_note(
            EXHIBITION_ID, "P2",
            [
                {"digitization_id": 4, "用途": "小展签", "展位": "W1"},
                {"digitization_id": 6, "用途": "大墙板", "展位": "W2"},
            ],
        )
        assert result["ok"] is True
        return result["entry"]

    def test_first_label_installs_independently(self, p2_note):
        result = ed.request_installation(EXHIBITION_ID, "P2", "W1", "小展签", 4, "布展员甲")
        assert result["ok"] is True
        assert result["entry"]["安装单号"].startswith("INS-")
        assert result["entry"]["素材编号"] in [i["素材编号"] for i in p2_note["items"]]

    def test_missing_license_no_sheet(self):
        result = ed.request_installation(EXHIBITION_ID, "P2", "W2", "大墙板", 8, "布展员乙")
        assert result["ok"] is False
        assert "展陈许可" in result["message"]
        assert _sheets() == []

    def test_insufficient_size_no_sheet(self):
        result = ed.request_installation(EXHIBITION_ID, "P2", "W2", "大墙板", 7, "布展员乙")
        assert result["ok"] is False
        assert "不能制作大墙板" in result["message"]
        assert _sheets() == []

    def test_undelivered_resource_cannot_be_claimed(self):
        # D 图满足小展签规格，但未列入交付单，现场不能直接领取。
        result = ed.request_installation(EXHIBITION_ID, "P2", "W9", "小展签", 7, "布展员乙")
        assert result["ok"] is False
        assert "交付单" in result["message"]

    def test_concurrent_duplicate_request_only_one_sheet(self, p2_note):
        outcomes: list[dict] = []
        barrier = threading.Barrier(2)

        def claim(requester: str) -> None:
            barrier.wait()
            outcomes.append(
                ed.request_installation(EXHIBITION_ID, "P2", "W2", "大墙板", 6, requester)
            )

        t1 = threading.Thread(target=claim, args=("布展员甲",))
        t2 = threading.Thread(target=claim, args=("布展员乙",))
        t1.start(); t2.start()
        t1.join(); t2.join()

        successes = [o for o in outcomes if o["ok"]]
        failures = [o for o in outcomes if not o["ok"]]
        assert len(successes) == 1
        assert len(failures) == 1
        assert "重复领图" in failures[0]["message"]
        assert len(_sheets()) == 1


class TestReceiveAndRecords:
    @pytest.fixture()
    def p2_note(self):
        result = ed.create_delivery_note(
            EXHIBITION_ID, "P2",
            [
                {"digitization_id": 4, "用途": "小展签", "展位": "W1"},
                {"digitization_id": 6, "用途": "大墙板", "展位": "W2"},
            ],
        )
        return result["entry"]

    def test_receive_records_plate_size_and_slot(self, p2_note):
        sheet = ed.request_installation(EXHIBITION_ID, "P2", "W1", "小展签", 4, "布展员甲")["entry"]
        result = ed.receive_material(int(sheet["id"]), "现场收件人")
        assert result["ok"] is True
        record = result["entry"]
        assert record["素材编号"] == sheet["素材编号"]
        assert record["展位"] == "W1"
        assert "mm" in record["实际尺寸"]

        # 素材编号可复查，且与交付单、安装单一致。
        listed = ed.list_receive_records(EXHIBITION_ID)
        assert any(r["素材编号"] == sheet["素材编号"] for r in listed)
        note = next(n for n in _notes() if n["单号"] == sheet["交付单号"])
        entry = next(i for i in note["items"] if i["素材编号"] == sheet["素材编号"])
        assert entry["签收状态"] == "已收件"

    def test_duplicate_receive_rejected(self, p2_note):
        sheet = ed.request_installation(EXHIBITION_ID, "P2", "W1", "小展签", 4, "布展员甲")["entry"]
        assert ed.receive_material(int(sheet["id"]), "甲")["ok"] is True
        again = ed.receive_material(int(sheet["id"]), "乙")
        assert again["ok"] is False


class TestRepairSupplementAndReconcile:
    def test_repair_then_independent_supplement_note(self):
        # 先按方案二出单并签收 C 图大墙板。
        first = ed.create_delivery_note(
            EXHIBITION_ID, "P2",
            [{"digitization_id": 6, "用途": "大墙板", "展位": "W2"}],
        )["entry"]
        sheet = ed.request_installation(EXHIBITION_ID, "P2", "W2", "大墙板", 6, "布展员甲")["entry"]
        ed.receive_material(int(sheet["id"]), "现场收件人")
        first_no = first["单号"]

        # B 原片修复完成后，补片必须产生独立的第二张交付单。
        repair = ed.complete_repair(5)
        assert repair["ok"] is True
        supplement = ed.create_delivery_note(
            EXHIBITION_ID, "P1",
            [{"digitization_id": 5, "用途": "大墙板", "展位": "W2"}],
        )
        assert supplement["ok"] is True
        second_no = supplement["entry"]["单号"]
        assert second_no != first_no
        assert len(_notes()) == 2
        assert supplement["entry"]["批次"] == 2

    def test_reconcile_suggests_c_before_repair_and_b_after(self):
        # 修复前：B 不可上墙，建议采用预先核准的 C。
        before = ed.reconcile_wall(EXHIBITION_ID, "P1", "W2")
        assert before["ok"] is True
        assert before["建议采用"] is not None
        assert int(before["建议采用"]["数字化资源ID"]) == 6
        b_candidate = next(c for c in before["候选图版"] if int(c["数字化资源ID"]) == 5)
        assert b_candidate["当前可上墙"] is False

        # 先签收 C 图，再修复 B 图。
        ed.create_delivery_note(
            EXHIBITION_ID, "P2",
            [{"digitization_id": 6, "用途": "大墙板", "展位": "W2"}],
        )
        sheet = ed.request_installation(EXHIBITION_ID, "P2", "W2", "大墙板", 6, "布展员甲")["entry"]
        ed.receive_material(int(sheet["id"]), "现场收件人")
        ed.complete_repair(5)

        # 核对视图能复查此前签收的图版、尺寸与展位。
        after = ed.reconcile_wall(EXHIBITION_ID, "P1", "W2")
        b_after = next(c for c in after["候选图版"] if int(c["数字化资源ID"]) == 5)
        assert b_after["当前可上墙"] is True
        assert int(after["建议采用"]["数字化资源ID"]) == 5  # 方案一原建议资源恢复可用
        received = after["该展位签收记录"]
        assert len(received) == 1
        assert received[0]["数字化资源ID"] == 6
        assert "mm" in received[0]["实际尺寸"]


class TestHttpApi:
    def test_preview_endpoint(self):
        payload = router.get_preview(EXHIBITION_ID)
        assert payload["ok"] is True
        assert len(payload["资源预览"]) >= 5

    def test_unlicensed_request_raises_400(self):
        payload = router.InstallationPayload(
            plan_id="P2", slot="W2", purpose="大墙板",
            digitization_id=8, requester="布展员乙",
        )
        with pytest.raises(HTTPException) as exc:
            router.request_installation(EXHIBITION_ID, payload)
        assert exc.value.status_code == 400
        assert "展陈许可" in exc.value.detail

    def test_note_endpoint_rejects_ineligible_with_400(self):
        payload = router.DeliveryNotePayload(
            plan_id="P2",
            items=[router.DeliveryItemPayload(digitization_id=8, 用途="大墙板", 展位="W2")],
        )
        with pytest.raises(HTTPException) as exc:
            router.create_note(EXHIBITION_ID, payload)
        assert exc.value.status_code == 400
