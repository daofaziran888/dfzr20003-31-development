"""巡展许可业务测试：可借筛查、预配冲突、改档与回执快照。

种子场景（tour_license.TourStore._seed）：
- 木雕《松鹤延年》（作品 4 / 知识产权 4）已在 A 馆接收，许可 TL-0001 覆盖
  2026-12-01~05，回执 TR-0001 已签收；
- B 馆持 2026-12-06~10 许可 TL-0002，申请 TA-0002 已受理未确认；
- A 馆续展同日拿到 2026-12-06~10 许可 TL-0003。

涉及状态流转的冲突演练一律在测试自建的作品上进行，避免污染种子场景。
"""
from __future__ import annotations

from app.services import tour_license
from app.store import store


def _make_work(name: str) -> tuple[int, int]:
    """登记一件新作品及其知识产权条目，返回 (作品ID, 知识产权ID)。"""
    works = store.rows("creation_work")
    work_id = max(int(row.get("id", 0)) for row in works) + 1
    works.append({
        "id": work_id, "status": "已确认", "pending": False, "abnormal": False,
        "作品名称": name, "所用技艺": "测试技艺", "创作周期": "2026-01-01",
        "尺寸规格": "", "登记编号": f"CREA-{work_id:04d}",
        "负责人": "", "生效版本": "", "备注说明": "",
    })
    ips = store.rows("ip_right")
    ip_id = max(int(row.get("id", 0)) for row in ips) + 1
    ips.append({
        "id": ip_id, "status": "已确认", "pending": False, "abnormal": False,
        "权利类型": "展览权", "权利人": "测试单位", "登记日期": "2026-11-01",
        "保护范围": name, "登记编号": f"IP_R-{ip_id:04d}",
        "负责人": "", "生效版本": "", "备注说明": "",
        "作品ID": work_id, "作品名称": name,
    })
    return work_id, ip_id


def _item_for(result: dict, work_id: int) -> dict:
    for item in result["items"]:
        if item["作品ID"] == work_id:
            return item
    raise AssertionError(f"筛查结果中找不到作品 {work_id}")


class TestAvailableWorksFilter:
    """测试1: 知识产权存量条目按展期+展出地点筛查可借作品"""

    def test_a_venue_second_half_borrowable(self):
        result = tour_license.available_works("2026-12-06", "2026-12-10", "A馆")
        assert result["ok"] is True
        item = _item_for(result, 4)
        assert item["可借"] is True
        assert item["匹配许可"]["许可编号"] == "TL-0003"

    def test_b_venue_second_half_borrowable(self):
        result = tour_license.available_works("2026-12-06", "2026-12-10", "B馆")
        item = _item_for(result, 4)
        assert item["可借"] is True
        assert item["匹配许可"]["许可编号"] == "TL-0002"

    def test_confirmed_first_half_not_borrowable(self):
        # 木雕 1-5 日已确认给 A 馆场次 TA-0001，同期不可再借
        result = tour_license.available_works("2026-12-01", "2026-12-05", "A馆")
        item = _item_for(result, 4)
        assert item["可借"] is False
        assert "已确认" in item["原因"]

    def test_location_specific_license_not_for_other_venue(self):
        # 指定地点的许可不能签给日期相同但地点不同的场次
        result = tour_license.available_works("2026-12-06", "2026-12-10", "C馆")
        item = _item_for(result, 4)
        assert item["可借"] is False
        assert "指定地点" in item["原因"]
        assert "C馆" in item["原因"]

    def test_partial_coverage_not_borrowable_for_full_period(self):
        # 有效期只覆盖前半展期的作品，不能生成全期可展的回执
        result = tour_license.available_works("2026-12-01", "2026-12-10", "A馆")
        item = _item_for(result, 4)
        assert item["可借"] is False
        assert "部分展期" in item["原因"]

    def test_invalid_period_rejected(self):
        result = tour_license.available_works("2026-12-10", "2026-12-06", "A馆")
        assert result["ok"] is False


class TestSubmitApplicationRules:
    """测试2: 预配请求须持指定地点且覆盖全期的有效许可"""

    def test_submit_without_license_rejected(self):
        work_id, _ = _make_work("无许可漆器")
        result = tour_license.submit_application(work_id, "A馆", "2026-12-06", "2026-12-10")
        assert result["ok"] is False
        assert "暂无有效巡展许可" in result["message"]

    def test_submit_with_wrong_venue_license_rejected(self):
        work_id, _ = _make_work("地点不符漆器")
        tour_license.register_license(work_id, "A馆", "2026-12-06", "2026-12-10")
        result = tour_license.submit_application(work_id, "B馆", "2026-12-06", "2026-12-10")
        assert result["ok"] is False
        assert "指定地点" in result["message"]

    def test_submit_with_partial_coverage_rejected(self):
        work_id, _ = _make_work("半程许可漆器")
        tour_license.register_license(work_id, "A馆", "2026-12-01", "2026-12-05")
        result = tour_license.submit_application(work_id, "A馆", "2026-12-01", "2026-12-10")
        assert result["ok"] is False
        assert "部分展期" in result["message"]

    def test_submit_ok_when_license_matches(self):
        work_id, _ = _make_work("许可齐备漆器")
        tour_license.register_license(work_id, "A馆", "2026-12-06", "2026-12-10")
        result = tour_license.submit_application(work_id, "A馆", "2026-12-06", "2026-12-10")
        assert result["ok"] is True
        entry = result["entry"]
        assert entry["状态"] == "已受理"
        assert entry["许可编号"]


class TestConfirmConflictWalkthrough:
    """测试3: 两馆同时预配同一实物后半段，确认时只能一家领到，另一家改档"""

    def test_full_walkthrough(self):
        work_id, _ = _make_work("巡展木雕·测试件")
        lic_a1 = tour_license.register_license(work_id, "甲馆", "2026-12-01", "2026-12-05")["entry"]
        lic_b = tour_license.register_license(work_id, "乙馆", "2026-12-06", "2026-12-10")["entry"]
        tour_license.register_license(work_id, "甲馆", "2026-12-06", "2026-12-10")

        # 前半段：甲馆 1-5 日确认并签收回执（实物已在甲馆接收）
        app_a1 = tour_license.submit_application(work_id, "甲馆", "2026-12-01", "2026-12-05")["entry"]
        confirmed = tour_license.confirm_application(app_a1["id"])
        assert confirmed["ok"] is True
        receipt_first = confirmed["receipt"]
        assert receipt_first["实际覆盖起"] == "2026-12-01"
        assert receipt_first["实际覆盖止"] == "2026-12-05"
        assert receipt_first["签收状态"] == "已签收"

        # 后半段：两馆分别筛查 6-10 日可展资料并同时提交预配，均受理
        app_b = tour_license.submit_application(work_id, "乙馆", "2026-12-06", "2026-12-10")["entry"]
        app_a2 = tour_license.submit_application(work_id, "甲馆", "2026-12-06", "2026-12-10")["entry"]
        assert app_b["状态"] == app_a2["状态"] == "已受理"

        # 甲馆先确认：领到木雕，生成 6-10 日回执
        confirm_a2 = tour_license.confirm_application(app_a2["id"])
        assert confirm_a2["ok"] is True
        assert confirm_a2["receipt"]["实际覆盖起"] == "2026-12-06"

        # 乙馆再确认：同一实物不能同时确认给展期重叠的两家馆
        confirm_b = tour_license.confirm_application(app_b["id"])
        assert confirm_b["ok"] is False
        assert "展期重叠" in confirm_b["message"]

        # 确认后乙馆场次在筛查中变为不可借
        check = tour_license.available_works("2026-12-06", "2026-12-10", "乙馆")
        assert _item_for(check, work_id)["可借"] is False

        # 乙馆场次办不成：在原申请上改档到 11-15 日
        modified = tour_license.modify_application(
            app_b["id"], new_period_start="2026-12-11", new_period_end="2026-12-15",
            reason="后半段档期冲突，顺延",
        )
        assert modified["ok"] is True
        entry = modified["entry"]
        assert entry["id"] == app_b["id"], "改档必须落在原申请上"
        assert entry["状态"] == "已受理"
        assert entry["展期起"] == "2026-12-11"
        assert len(entry["改档记录"]) == 1

        # 原许可只覆盖 6-10 日，改档后的新档期暂不能确认
        blocked = tour_license.confirm_application(app_b["id"])
        assert blocked["ok"] is False
        assert "部分展期" in blocked["message"]

        # 乙馆许可变更到 11-15 日后即可确认，生成新回执
        changed = tour_license.change_license(
            lic_b["id"], new_valid_start="2026-12-11", new_valid_end="2026-12-15",
            note="配合改档顺延",
        )
        assert changed["ok"] is True
        assert changed["entry"]["状态"] == "已变更"
        confirm_b2 = tour_license.confirm_application(app_b["id"])
        assert confirm_b2["ok"] is True
        assert confirm_b2["receipt"]["实际覆盖起"] == "2026-12-11"
        assert confirm_b2["receipt"]["实际覆盖止"] == "2026-12-15"

        # 变更甲馆 1-5 日许可：已签收的原始回执日期不得被改写
        tour_license.change_license(lic_a1["id"], new_valid_end="2026-12-07", note="许可延期")
        receipts = tour_license.list_receipts(work_id=work_id)["items"]
        first = [r for r in receipts if r["回执编号"] == receipt_first["回执编号"]][0]
        assert first["实际覆盖起"] == "2026-12-01"
        assert first["实际覆盖止"] == "2026-12-05"

        # 回查：该实物共三笔回执，各自覆盖期互不重叠
        spans = sorted((r["实际覆盖起"], r["实际覆盖止"]) for r in receipts)
        assert spans == [("2026-12-01", "2026-12-05"),
                         ("2026-12-06", "2026-12-10"),
                         ("2026-12-11", "2026-12-15")]


class TestModifyApplicationRules:
    """测试4: 改档约束"""

    def test_confirmed_application_cannot_modify(self):
        # 种子 TA-0001 已确认并生成回执，不能再改档
        result = tour_license.modify_application(1, new_period_start="2026-12-02")
        assert result["ok"] is False
        assert "不能" in result["message"]

    def test_modify_requires_at_least_one_change(self):
        work_id, _ = _make_work("改档校验漆器")
        tour_license.register_license(work_id, "A馆", "2026-12-06", "2026-12-10")
        app = tour_license.submit_application(work_id, "A馆", "2026-12-06", "2026-12-10")["entry"]
        result = tour_license.modify_application(app["id"])
        assert result["ok"] is False

    def test_modify_to_uncovered_period_keeps_open_status(self):
        work_id, _ = _make_work("改档待许可漆器")
        tour_license.register_license(work_id, "A馆", "2026-12-06", "2026-12-10")
        app = tour_license.submit_application(work_id, "A馆", "2026-12-06", "2026-12-10")["entry"]
        result = tour_license.modify_application(app["id"], new_venue="C馆")
        assert result["ok"] is True
        assert "暂无许可覆盖新档期" in result["message"]
        assert result["entry"]["状态"] == "已受理"


class TestReceiptSnapshot:
    """测试5: 许可变更不改写已签收回执，原场次许可可回查"""

    def test_license_change_keeps_receipt_dates(self):
        work_id, _ = _make_work("快照校验漆器")
        lic = tour_license.register_license(work_id, "D馆", "2026-12-01", "2026-12-05")["entry"]
        app = tour_license.submit_application(work_id, "D馆", "2026-12-01", "2026-12-05")["entry"]
        receipt = tour_license.confirm_application(app["id"])["receipt"]

        changed = tour_license.change_license(lic["id"], new_valid_end="2026-12-09")
        assert changed["ok"] is True
        assert changed["entry"]["有效期止"] == "2026-12-09"
        assert len(changed["entry"]["变更记录"]) == 1

        receipts = tour_license.list_receipts(work_id=work_id)["items"]
        assert len(receipts) == 1
        assert receipts[0]["回执编号"] == receipt["回执编号"]
        assert receipts[0]["实际覆盖起"] == "2026-12-01"
        assert receipts[0]["实际覆盖止"] == "2026-12-05"

    def test_seed_receipt_queryable_by_venue(self):
        # 凭原回执核对 A 馆此前 1 至 5 日的实际展出日期
        result = tour_license.list_receipts(venue="A馆")
        assert result["ok"] is True
        seed = [r for r in result["items"] if r["回执编号"] == "TR-0001"]
        assert len(seed) == 1
        assert seed[0]["展出地点"] == "A馆"
        assert seed[0]["实际覆盖起"] == "2026-12-01"
        assert seed[0]["实际覆盖止"] == "2026-12-05"
        assert seed[0]["签收状态"] == "已签收"
