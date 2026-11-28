"""巡展许可领域服务：按展期与展出地点筛查可借作品、预配申请、确认生成许可回执。

业务规则：
- 指定地点的许可不能签给日期相同但地点不同的场次；
- 许可有效期只覆盖部分展期的作品，不能生成全期可展的回执；
- 同一件实物不能同时确认给展期重叠的两家馆；
- 已签收的许可回执是快照，之后变更许可不得更改回执上实际覆盖的日期；
- 场次办不成时，可在原展品申请上改档（展期/地点），随后重新确认。

巡展内部数据（许可、申请、回执）放在本模块自己的仓库里，不混进通用
store 的 18 个业务模块总览；作品、知识产权、展览场次仍从通用 store 读取。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.store import store

ACTIVE_LICENSE_STATUSES = ("有效", "已变更")
APPLICATION_OPEN = "已受理"
APPLICATION_CONFIRMED = "已确认"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class TourStore:
    """巡展业务的内存仓库：巡展许可、预配申请、许可回执三张表。"""

    def __init__(self) -> None:
        self.licenses: list[dict[str, Any]] = []
        self.applications: list[dict[str, Any]] = []
        self.receipts: list[dict[str, Any]] = []
        self._seed()

    def _seed(self) -> None:
        """预置巡展冲突场景。

        木雕《松鹤延年》（作品 4，知识产权 4）已在 A 馆接收，原许可 TL-0001
        只覆盖 12 月 1-5 日且回执已签收；B 馆持 6-10 日许可 TL-0002，入展
        申请已受理未确认；酝酿续展的 A 馆同日也拿到 6-10 日许可 TL-0003。
        """
        self.licenses.extend([
            {"id": 1, "许可编号": "TL-0001", "作品ID": 4, "作品名称": "木雕《松鹤延年》",
             "知识产权ID": 4, "指定地点": "A馆", "有效期起": "2026-12-01", "有效期止": "2026-12-05",
             "状态": "有效", "签发时间": "2026-11-20T09:00:00", "变更记录": []},
            {"id": 2, "许可编号": "TL-0002", "作品ID": 4, "作品名称": "木雕《松鹤延年》",
             "知识产权ID": 4, "指定地点": "B馆", "有效期起": "2026-12-06", "有效期止": "2026-12-10",
             "状态": "有效", "签发时间": "2026-11-25T10:00:00", "变更记录": []},
            {"id": 3, "许可编号": "TL-0003", "作品ID": 4, "作品名称": "木雕《松鹤延年》",
             "知识产权ID": 4, "指定地点": "A馆", "有效期起": "2026-12-06", "有效期止": "2026-12-10",
             "状态": "有效", "签发时间": "2026-11-25T10:00:00", "变更记录": []},
        ])
        self.applications.extend([
            {"id": 1, "申请编号": "TA-0001", "展览ID": 4, "场次名称": "A馆·非遗木雕精品展",
             "申请馆": "A馆", "展期起": "2026-12-01", "展期止": "2026-12-05",
             "作品ID": 4, "作品名称": "木雕《松鹤延年》", "许可ID": 1, "许可编号": "TL-0001",
             "状态": APPLICATION_CONFIRMED, "受理时间": "2026-11-21T09:30:00",
             "确认时间": "2026-11-22T14:00:00", "改档记录": []},
            {"id": 2, "申请编号": "TA-0002", "展览ID": 5, "场次名称": "B馆·木雕巡展",
             "申请馆": "B馆", "展期起": "2026-12-06", "展期止": "2026-12-10",
             "作品ID": 4, "作品名称": "木雕《松鹤延年》", "许可ID": 2, "许可编号": "TL-0002",
             "状态": APPLICATION_OPEN, "受理时间": "2026-11-26T11:00:00",
             "确认时间": None, "改档记录": []},
        ])
        self.receipts.append(
            {"id": 1, "回执编号": "TR-0001", "申请ID": 1, "申请编号": "TA-0001",
             "展览ID": 4, "场次名称": "A馆·非遗木雕精品展",
             "作品ID": 4, "作品名称": "木雕《松鹤延年》", "展出地点": "A馆",
             "实际覆盖起": "2026-12-01", "实际覆盖止": "2026-12-05",
             "来源许可ID": 1, "来源许可编号": "TL-0001",
             "签收状态": "已签收", "签发时间": "2026-11-22T14:00:00"},
        )

    def next_id(self, table: str) -> int:
        rows = getattr(self, table)
        return max((int(row.get("id", 0)) for row in rows), default=0) + 1


tour_store = TourStore()


# ── 内部工具 ────────────────────────────────────────────────────

def _parse_day(value: Any, field: str) -> tuple[date | None, str | None]:
    try:
        return date.fromisoformat(str(value or "").strip()), None
    except ValueError:
        return None, f"{field}格式应为 YYYY-MM-DD，实际为「{value}」"


def _days_overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
    return a_start <= b_end and b_start <= a_end


def _find_license(license_id: Any) -> dict[str, Any] | None:
    for lic in tour_store.licenses:
        if int(lic.get("id", 0)) == int(license_id):
            return lic
    return None


def _find_application(application_id: Any) -> dict[str, Any] | None:
    for app in tour_store.applications:
        if int(app.get("id", 0)) == int(application_id):
            return app
    return None


def _active_licenses(work_id: int) -> list[dict[str, Any]]:
    return [
        lic for lic in tour_store.licenses
        if int(lic.get("作品ID", 0)) == work_id and lic.get("状态") in ACTIVE_LICENSE_STATUSES
    ]


def _license_covers(lic: dict[str, Any], start: date, end: date) -> bool:
    lic_start = date.fromisoformat(str(lic["有效期起"]))
    lic_end = date.fromisoformat(str(lic["有效期止"]))
    return lic_start <= start and lic_end >= end


def _confirmed_conflicts(
    work_id: int, start: date, end: date, exclude_id: int | None = None,
) -> list[dict[str, Any]]:
    """同一实物已确认且展期重叠的其他场次申请。"""
    conflicts = []
    for app in tour_store.applications:
        if exclude_id is not None and int(app.get("id", 0)) == exclude_id:
            continue
        if int(app.get("作品ID", 0)) != work_id or app.get("状态") != APPLICATION_CONFIRMED:
            continue
        app_start = date.fromisoformat(str(app["展期起"]))
        app_end = date.fromisoformat(str(app["展期止"]))
        if _days_overlap(start, end, app_start, app_end):
            conflicts.append(app)
    return conflicts


def _match_license(
    work_id: int, venue: str, start: date, end: date,
) -> tuple[dict[str, Any] | None, str]:
    """为（作品, 地点, 展期）匹配可用许可；返回 (许可, 失败原因)。"""
    licenses = _active_licenses(work_id)
    for lic in licenses:
        if lic.get("指定地点") == venue and _license_covers(lic, start, end):
            return lic, ""
    same_venue = [lic for lic in licenses if lic.get("指定地点") == venue]
    if same_venue:
        spans = "、".join(
            f"{lic['许可编号']}（{lic['有效期起']}至{lic['有效期止']}）" for lic in same_venue
        )
        return None, f"许可有效期仅覆盖部分展期（{spans}），不能生成全期可展的回执"
    if licenses:
        places = "、".join(sorted({str(lic.get("指定地点", "")) for lic in licenses}))
        return None, f"许可指定地点为{places}，不能签给地点不同的{venue}场次"
    return None, "该作品暂无有效巡展许可"


def _license_brief(lic: dict[str, Any]) -> dict[str, Any]:
    return {
        "许可ID": lic["id"],
        "许可编号": lic["许可编号"],
        "指定地点": lic["指定地点"],
        "有效期起": lic["有效期起"],
        "有效期止": lic["有效期止"],
    }


# ── 可借作品筛查（知识产权存量条目按展期+地点过滤） ──────────────

def available_works(period_start: str, period_end: str, venue: str) -> dict[str, Any]:
    """按巡展期限与展出地点，筛查知识产权存量条目中的可借作品。"""
    start, err = _parse_day(period_start, "展期起")
    if err:
        return {"ok": False, "message": err}
    end, err = _parse_day(period_end, "展期止")
    if err:
        return {"ok": False, "message": err}
    assert start is not None and end is not None
    if end < start:
        return {"ok": False, "message": "展期止不能早于展期起"}
    venue = (venue or "").strip()
    if not venue:
        return {"ok": False, "message": "展出地点不能为空"}

    items: list[dict[str, Any]] = []
    for ip in store.rows("ip_right"):
        work_id = ip.get("作品ID")
        if not work_id:
            continue
        work = store.find("creation_work", int(work_id))
        if work is None:
            continue
        lic, reason = _match_license(int(work_id), venue, start, end)
        conflicts = _confirmed_conflicts(int(work_id), start, end)
        if lic is not None and conflicts:
            conflict = conflicts[0]
            reason = (
                f"实物已确认给展期重叠的{conflict['申请馆']}场次{conflict['申请编号']}"
                f"（{conflict['展期起']}至{conflict['展期止']}）"
            )
        usable = lic is not None and not conflicts
        items.append({
            "知识产权ID": ip.get("id"),
            "登记编号": ip.get("登记编号", ""),
            "权利类型": ip.get("权利类型", ""),
            "权利人": ip.get("权利人", ""),
            "作品ID": work.get("id"),
            "作品名称": work.get("作品名称", ""),
            "可借": usable,
            "原因": "" if usable else reason,
            "匹配许可": _license_brief(lic) if lic else None,
        })
    return {
        "ok": True,
        "query": {"展期起": str(start), "展期止": str(end), "展出地点": venue},
        "items": items,
    }


# ── 巡展许可签发与变更 ──────────────────────────────────────────

def register_license(
    work_id: int,
    venue: str,
    valid_start: str,
    valid_end: str,
    ip_right_id: int | None = None,
) -> dict[str, Any]:
    """签发巡展许可：指定作品、地点与有效期。"""
    work = store.find("creation_work", int(work_id))
    if work is None:
        return {"ok": False, "message": f"作品 {work_id} 不存在"}
    start, err = _parse_day(valid_start, "有效期起")
    if err:
        return {"ok": False, "message": err}
    end, err = _parse_day(valid_end, "有效期止")
    if err:
        return {"ok": False, "message": err}
    assert start is not None and end is not None
    if end < start:
        return {"ok": False, "message": "有效期止不能早于有效期起"}
    venue = (venue or "").strip()
    if not venue:
        return {"ok": False, "message": "指定地点不能为空"}
    if ip_right_id is not None and store.find("ip_right", int(ip_right_id)) is None:
        return {"ok": False, "message": f"知识产权 {ip_right_id} 不存在"}

    license_id = tour_store.next_id("licenses")
    lic = {
        "id": license_id,
        "许可编号": f"TL-{license_id:04d}",
        "作品ID": int(work_id),
        "作品名称": work.get("作品名称", ""),
        "知识产权ID": int(ip_right_id) if ip_right_id is not None else None,
        "指定地点": venue,
        "有效期起": str(start),
        "有效期止": str(end),
        "状态": "有效",
        "签发时间": _now(),
        "变更记录": [],
    }
    tour_store.licenses.append(lic)
    return {"ok": True, "message": f"巡展许可{lic['许可编号']}已签发", "entry": lic}


def change_license(
    license_id: int,
    new_valid_start: str | None = None,
    new_valid_end: str | None = None,
    new_venue: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """变更许可有效期/地点。已签收的许可回执是快照，此处一律不回写。"""
    lic = _find_license(license_id)
    if lic is None:
        return {"ok": False, "message": f"巡展许可 {license_id} 不存在"}
    start_str = str(new_valid_start).strip() if new_valid_start else str(lic["有效期起"])
    end_str = str(new_valid_end).strip() if new_valid_end else str(lic["有效期止"])
    venue = str(new_venue).strip() if new_venue else str(lic["指定地点"])
    start, err = _parse_day(start_str, "新有效期起")
    if err:
        return {"ok": False, "message": err}
    end, err = _parse_day(end_str, "新有效期止")
    if err:
        return {"ok": False, "message": err}
    assert start is not None and end is not None
    if end < start:
        return {"ok": False, "message": "新有效期止不能早于新有效期起"}

    record = {
        "时间": _now(),
        "原有效期起": lic["有效期起"],
        "原有效期止": lic["有效期止"],
        "原指定地点": lic["指定地点"],
        "新有效期起": str(start),
        "新有效期止": str(end),
        "新指定地点": venue,
        "说明": (note or "").strip(),
    }
    lic["有效期起"] = str(start)
    lic["有效期止"] = str(end)
    lic["指定地点"] = venue
    lic["状态"] = "已变更"
    lic.setdefault("变更记录", []).append(record)
    return {
        "ok": True,
        "message": f"许可{lic['许可编号']}已变更；已签收回执的实际覆盖日期保持原样，可回查",
        "entry": lic,
    }


def list_licenses(work_id: int | None = None) -> dict[str, Any]:
    rows = tour_store.licenses
    if work_id is not None:
        rows = [row for row in rows if int(row.get("作品ID", 0)) == int(work_id)]
    return {"ok": True, "items": [dict(row) for row in rows]}


# ── 预配申请：受理、确认、改档 ───────────────────────────────────

def submit_application(
    work_id: int,
    venue: str,
    period_start: str,
    period_end: str,
    exhibition_id: int | None = None,
) -> dict[str, Any]:
    """提交预配请求：须持指定地点且覆盖全期的有效许可，受理后状态为已受理。"""
    work = store.find("creation_work", int(work_id))
    if work is None:
        return {"ok": False, "message": f"作品 {work_id} 不存在"}
    start, err = _parse_day(period_start, "展期起")
    if err:
        return {"ok": False, "message": err}
    end, err = _parse_day(period_end, "展期止")
    if err:
        return {"ok": False, "message": err}
    assert start is not None and end is not None
    if end < start:
        return {"ok": False, "message": "展期止不能早于展期起"}
    venue = (venue or "").strip()
    if not venue:
        return {"ok": False, "message": "申请馆（展出地点）不能为空"}

    lic, reason = _match_license(int(work_id), venue, start, end)
    if lic is None:
        return {"ok": False, "message": f"预配被拒：{reason}"}
    conflicts = _confirmed_conflicts(int(work_id), start, end)
    if conflicts:
        conflict = conflicts[0]
        return {
            "ok": False,
            "message": (
                f"预配被拒：实物已确认给展期重叠的{conflict['申请馆']}场次"
                f"{conflict['申请编号']}（{conflict['展期起']}至{conflict['展期止']}）"
            ),
        }

    exhibition = store.find("exhibition", int(exhibition_id)) if exhibition_id else None
    app_id = tour_store.next_id("applications")
    application = {
        "id": app_id,
        "申请编号": f"TA-{app_id:04d}",
        "展览ID": exhibition.get("id") if exhibition else None,
        "场次名称": exhibition.get("展览主题", "") if exhibition else "",
        "申请馆": venue,
        "展期起": str(start),
        "展期止": str(end),
        "作品ID": int(work_id),
        "作品名称": work.get("作品名称", ""),
        "许可ID": lic["id"],
        "许可编号": lic["许可编号"],
        "状态": APPLICATION_OPEN,
        "受理时间": _now(),
        "确认时间": None,
        "改档记录": [],
    }
    tour_store.applications.append(application)
    return {"ok": True, "message": f"预配申请{application['申请编号']}已受理", "entry": application}


def confirm_application(application_id: int) -> dict[str, Any]:
    """确认预配申请：核验许可与展期冲突后签发场次可用许可回执。"""
    app = _find_application(application_id)
    if app is None:
        return {"ok": False, "message": f"预配申请 {application_id} 不存在"}
    if app.get("状态") != APPLICATION_OPEN:
        return {"ok": False, "message": f"申请{app['申请编号']}当前状态为{app.get('状态')}，仅已受理的申请可确认"}

    start = date.fromisoformat(str(app["展期起"]))
    end = date.fromisoformat(str(app["展期止"]))
    lic = _find_license(app.get("许可ID"))
    if lic is None or lic.get("状态") not in ACTIVE_LICENSE_STATUSES:
        return {"ok": False, "message": f"许可{app.get('许可编号')}已失效，不能确认排期"}
    if lic.get("指定地点") != app.get("申请馆"):
        return {
            "ok": False,
            "message": (
                f"许可{lic['许可编号']}指定地点为{lic.get('指定地点')}，"
                f"不能签给地点不同的{app.get('申请馆')}场次"
            ),
        }
    if not _license_covers(lic, start, end):
        return {
            "ok": False,
            "message": (
                f"许可{lic['许可编号']}有效期{lic['有效期起']}至{lic['有效期止']}"
                f"仅覆盖部分展期，不能生成全期可展的回执"
            ),
        }
    conflicts = _confirmed_conflicts(int(app["作品ID"]), start, end, exclude_id=int(app["id"]))
    if conflicts:
        conflict = conflicts[0]
        return {
            "ok": False,
            "message": (
                "确认被拒：同一件实物不能同时确认给展期重叠的两家馆，"
                f"实物已确认给{conflict['申请馆']}场次{conflict['申请编号']}"
                f"（{conflict['展期起']}至{conflict['展期止']}）"
            ),
        }

    app["状态"] = APPLICATION_CONFIRMED
    app["确认时间"] = _now()
    receipt_id = tour_store.next_id("receipts")
    receipt = {
        "id": receipt_id,
        "回执编号": f"TR-{receipt_id:04d}",
        "申请ID": app["id"],
        "申请编号": app["申请编号"],
        "展览ID": app.get("展览ID"),
        "场次名称": app.get("场次名称", ""),
        "作品ID": app["作品ID"],
        "作品名称": app.get("作品名称", ""),
        "展出地点": app.get("申请馆", ""),
        "实际覆盖起": app["展期起"],
        "实际覆盖止": app["展期止"],
        "来源许可ID": lic["id"],
        "来源许可编号": lic["许可编号"],
        "签收状态": "已签收",
        "签发时间": app["确认时间"],
    }
    tour_store.receipts.append(receipt)
    return {
        "ok": True,
        "message": f"申请{app['申请编号']}已确认，许可回执{receipt['回执编号']}已签发",
        "entry": app,
        "receipt": receipt,
    }


def modify_application(
    application_id: int,
    new_period_start: str | None = None,
    new_period_end: str | None = None,
    new_venue: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """改档：场次办不成时，在原展品申请上调整展期/地点，随后可重新确认。"""
    app = _find_application(application_id)
    if app is None:
        return {"ok": False, "message": f"预配申请 {application_id} 不存在"}
    if app.get("状态") != APPLICATION_OPEN:
        return {"ok": False, "message": f"申请{app['申请编号']}已确认并生成回执，不能在原申请上改档"}
    if not any([new_period_start, new_period_end, new_venue]):
        return {"ok": False, "message": "改档至少提供一项新展期或新地点"}

    start_str = str(new_period_start).strip() if new_period_start else str(app["展期起"])
    end_str = str(new_period_end).strip() if new_period_end else str(app["展期止"])
    venue = str(new_venue).strip() if new_venue else str(app["申请馆"])
    start, err = _parse_day(start_str, "新展期起")
    if err:
        return {"ok": False, "message": err}
    end, err = _parse_day(end_str, "新展期止")
    if err:
        return {"ok": False, "message": err}
    assert start is not None and end is not None
    if end < start:
        return {"ok": False, "message": "新展期止不能早于新展期起"}

    record = {
        "时间": _now(),
        "原展期起": app["展期起"],
        "原展期止": app["展期止"],
        "原申请馆": app["申请馆"],
        "新展期起": str(start),
        "新展期止": str(end),
        "新申请馆": venue,
        "原因": (reason or "").strip(),
    }
    app["展期起"] = str(start)
    app["展期止"] = str(end)
    app["申请馆"] = venue
    app.setdefault("改档记录", []).append(record)

    # 改档后重新匹配许可：原许可可能不再覆盖新档期/新地点
    lic, match_reason = _match_license(int(app["作品ID"]), venue, start, end)
    if lic is not None:
        app["许可ID"] = lic["id"]
        app["许可编号"] = lic["许可编号"]
        note = f"，已重新匹配许可{lic['许可编号']}"
    else:
        note = f"，但暂无许可覆盖新档期（{match_reason}），确认前需先取得许可"
    return {
        "ok": True,
        "message": f"申请{app['申请编号']}已改档至{venue} {start}至{end}{note}",
        "entry": app,
    }


def list_applications(work_id: int | None = None, status: str | None = None) -> dict[str, Any]:
    rows = tour_store.applications
    if work_id is not None:
        rows = [row for row in rows if int(row.get("作品ID", 0)) == int(work_id)]
    if status:
        rows = [row for row in rows if row.get("状态") == status]
    return {"ok": True, "items": [dict(row) for row in rows]}


# ── 许可回执回查 ────────────────────────────────────────────────

def list_receipts(work_id: int | None = None, venue: str | None = None) -> dict[str, Any]:
    """回查已签收的许可回执；回执为签发时快照，不随许可变更改写。"""
    rows = tour_store.receipts
    if work_id is not None:
        rows = [row for row in rows if int(row.get("作品ID", 0)) == int(work_id)]
    if venue:
        rows = [row for row in rows if row.get("展出地点") == venue.strip()]
    return {"ok": True, "items": [dict(row) for row in rows]}
