/** 巡展许可接口封装：可借筛查、预配申请、确认回执、改档与许可变更。 */
import { request } from './client'

export type TourMatchedLicense = {
  许可ID: number
  许可编号: string
  指定地点: string
  有效期起: string
  有效期止: string
}

export type TourAvailableWork = {
  知识产权ID: number
  登记编号: string
  权利类型: string
  权利人: string
  作品ID: number
  作品名称: string
  可借: boolean
  原因: string
  匹配许可: TourMatchedLicense | null
}

export type TourLicense = {
  id: number
  许可编号: string
  作品ID: number
  作品名称: string
  知识产权ID: number | null
  指定地点: string
  有效期起: string
  有效期止: string
  状态: string
  签发时间: string
  变更记录: Array<Record<string, string>>
}

export type TourApplication = {
  id: number
  申请编号: string
  展览ID: number | null
  场次名称: string
  申请馆: string
  展期起: string
  展期止: string
  作品ID: number
  作品名称: string
  许可ID: number
  许可编号: string
  状态: string
  受理时间: string
  确认时间: string | null
  改档记录: Array<Record<string, string>>
}

export type TourReceipt = {
  id: number
  回执编号: string
  申请ID: number
  申请编号: string
  展览ID: number | null
  场次名称: string
  作品ID: number
  作品名称: string
  展出地点: string
  实际覆盖起: string
  实际覆盖止: string
  来源许可ID: number
  来源许可编号: string
  签收状态: string
  签发时间: string
}

type TourListResult<T> = { ok: boolean; items: T[] }
type TourActionResult = {
  ok: boolean
  message: string
  entry?: Record<string, unknown>
  receipt?: TourReceipt
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `接口返回 ${response.status}`
    try {
      const body = (await response.json()) as { detail?: string }
      if (body?.detail) detail = String(body.detail)
    } catch {
      // 保留默认错误描述
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

async function getTour<T>(path: string): Promise<T> {
  return parseResponse<T>(await request(path))
}

async function postTour<T>(path: string, body?: unknown): Promise<T> {
  return parseResponse<T>(
    await request(path, {
      method: 'POST',
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  )
}

export async function fetchAvailableWorks(
  periodStart: string,
  periodEnd: string,
  venue: string,
): Promise<TourListResult<TourAvailableWork>> {
  const query = new URLSearchParams({
    period_start: periodStart,
    period_end: periodEnd,
    venue,
  }).toString()
  return getTour(`/api/tour/available-works?${query}`)
}

export async function fetchLicenses(): Promise<TourListResult<TourLicense>> {
  return getTour('/api/tour/licenses')
}

export async function changeLicense(
  licenseId: number,
  payload: { new_valid_start?: string; new_valid_end?: string; new_venue?: string; note?: string },
): Promise<TourActionResult> {
  return postTour(`/api/tour/licenses/${licenseId}/change`, payload)
}

export async function fetchApplications(): Promise<TourListResult<TourApplication>> {
  return getTour('/api/tour/applications')
}

export async function submitApplication(payload: {
  work_id: number
  venue: string
  period_start: string
  period_end: string
  exhibition_id?: number
}): Promise<TourActionResult> {
  return postTour('/api/tour/applications', payload)
}

export async function confirmApplication(applicationId: number): Promise<TourActionResult> {
  return postTour(`/api/tour/applications/${applicationId}/confirm`)
}

export async function modifyApplication(
  applicationId: number,
  payload: {
    new_period_start?: string
    new_period_end?: string
    new_venue?: string
    reason?: string
  },
): Promise<TourActionResult> {
  return postTour(`/api/tour/applications/${applicationId}/modify`, payload)
}

export async function fetchReceipts(venue = ''): Promise<TourListResult<TourReceipt>> {
  const query = venue ? `?venue=${encodeURIComponent(venue)}` : ''
  return getTour(`/api/tour/receipts${query}`)
}
