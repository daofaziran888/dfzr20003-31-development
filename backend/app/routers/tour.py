"""巡展许可路由：可借作品筛查、预配申请、确认回执、改档与许可变更。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services import tour_license

router = APIRouter(prefix="/api/tour", tags=["巡展许可"])


class LicensePayload(BaseModel):
    work_id: int
    venue: str
    valid_start: str
    valid_end: str
    ip_right_id: int | None = None


class LicenseChangePayload(BaseModel):
    new_valid_start: str | None = None
    new_valid_end: str | None = None
    new_venue: str | None = None
    note: str | None = None


class ApplicationPayload(BaseModel):
    work_id: int
    venue: str
    period_start: str
    period_end: str
    exhibition_id: int | None = None


class ApplicationModifyPayload(BaseModel):
    new_period_start: str | None = None
    new_period_end: str | None = None
    new_venue: str | None = None
    reason: str | None = None


def _result(payload: dict[str, Any]) -> dict[str, Any]:
    if not payload.get("ok"):
        raise HTTPException(status_code=400, detail=payload.get("message", "操作失败"))
    return payload


# ── 可借作品筛查 ──

@router.get("/available-works")
def available_works(
    period_start: str = Query(..., description="展期起，YYYY-MM-DD"),
    period_end: str = Query(..., description="展期止，YYYY-MM-DD"),
    venue: str = Query(..., description="展出地点"),
) -> dict[str, Any]:
    """按巡展期限与展出地点，筛查知识产权存量条目中的可借作品。"""
    return _result(tour_license.available_works(period_start, period_end, venue))


# ── 巡展许可 ──

@router.get("/licenses")
def list_licenses(work_id: int | None = Query(default=None)) -> dict[str, Any]:
    return tour_license.list_licenses(work_id)


@router.post("/licenses")
def register_license(payload: LicensePayload) -> dict[str, Any]:
    return _result(tour_license.register_license(
        work_id=payload.work_id,
        venue=payload.venue,
        valid_start=payload.valid_start,
        valid_end=payload.valid_end,
        ip_right_id=payload.ip_right_id,
    ))


@router.post("/licenses/{license_id}/change")
def change_license(license_id: int, payload: LicenseChangePayload) -> dict[str, Any]:
    """变更许可有效期/地点；已签收的许可回执保持原覆盖日期。"""
    return _result(tour_license.change_license(
        license_id,
        new_valid_start=payload.new_valid_start,
        new_valid_end=payload.new_valid_end,
        new_venue=payload.new_venue,
        note=payload.note,
    ))


# ── 预配申请 ──

@router.get("/applications")
def list_applications(
    work_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
) -> dict[str, Any]:
    return tour_license.list_applications(work_id, status)


@router.post("/applications")
def submit_application(payload: ApplicationPayload) -> dict[str, Any]:
    return _result(tour_license.submit_application(
        work_id=payload.work_id,
        venue=payload.venue,
        period_start=payload.period_start,
        period_end=payload.period_end,
        exhibition_id=payload.exhibition_id,
    ))


@router.post("/applications/{application_id}/confirm")
def confirm_application(application_id: int) -> dict[str, Any]:
    return _result(tour_license.confirm_application(application_id))


@router.post("/applications/{application_id}/modify")
def modify_application(application_id: int, payload: ApplicationModifyPayload) -> dict[str, Any]:
    return _result(tour_license.modify_application(
        application_id,
        new_period_start=payload.new_period_start,
        new_period_end=payload.new_period_end,
        new_venue=payload.new_venue,
        reason=payload.reason,
    ))


# ── 许可回执回查 ──

@router.get("/receipts")
def list_receipts(
    work_id: int | None = Query(default=None),
    venue: str | None = Query(default=None),
) -> dict[str, Any]:
    return tour_license.list_receipts(work_id, venue)
