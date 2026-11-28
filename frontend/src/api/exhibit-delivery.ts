/** 布展素材交付接口封装：预览、交付单、领图安装单、收件、修复补片、墙面核对。 */
import { request } from './client'
import type {
  ActionResponse,
  DeliveryItemInput,
  DeliveryNote,
  DeliveryNoteResult,
  InstallationSheet,
  PreviewResult,
  ReceiveRecord,
  ReconcileResult,
} from '@/domain/exhibit-delivery'

const BASE = '/api/exhibit-delivery'

async function readJson<T>(response: Response): Promise<T> {
  const payload = await response.json()
  if (!response.ok) {
    throw new Error(payload.detail ?? payload.message ?? '接口请求失败')
  }
  return payload as T
}

export async function fetchPreview(exhibitionId: number): Promise<PreviewResult> {
  const response = await request(`${BASE}/exhibitions/${exhibitionId}/preview`)
  return readJson<PreviewResult>(response)
}

export async function createDeliveryNote(
  exhibitionId: number,
  planId: string,
  items: DeliveryItemInput[],
): Promise<DeliveryNoteResult> {
  const response = await request(`${BASE}/exhibitions/${exhibitionId}/notes`, {
    method: 'POST',
    body: JSON.stringify({ plan_id: planId, items }),
  })
  return readJson<DeliveryNoteResult>(response)
}

export async function listDeliveryNotes(exhibitionId: number): Promise<DeliveryNote[]> {
  const response = await request(`${BASE}/exhibitions/${exhibitionId}/notes`)
  const payload = await readJson<{ ok: boolean; items: DeliveryNote[] }>(response)
  return payload.items
}

export async function requestInstallation(input: {
  exhibitionId: number
  planId: string
  slot: string
  purpose: string
  digitizationId: number
  requester: string
}): Promise<ActionResponse & { entry?: InstallationSheet }> {
  const response = await request(
    `${BASE}/exhibitions/${input.exhibitionId}/installation-requests`,
    {
      method: 'POST',
      body: JSON.stringify({
        plan_id: input.planId,
        slot: input.slot,
        purpose: input.purpose,
        digitization_id: input.digitizationId,
        requester: input.requester,
      }),
    },
  )
  return readJson(response)
}

export async function listInstallationRequests(exhibitionId: number): Promise<InstallationSheet[]> {
  const response = await request(`${BASE}/exhibitions/${exhibitionId}/installation-requests`)
  const payload = await readJson<{ ok: boolean; items: InstallationSheet[] }>(response)
  return payload.items
}

export async function receiveMaterial(
  installationId: number,
  receiver: string,
): Promise<ActionResponse> {
  const response = await request(`${BASE}/installation-requests/${installationId}/receive`, {
    method: 'POST',
    body: JSON.stringify({ receiver }),
  })
  return readJson<ActionResponse>(response)
}

export async function listReceiveRecords(exhibitionId: number): Promise<ReceiveRecord[]> {
  const response = await request(`${BASE}/exhibitions/${exhibitionId}/receive-records`)
  const payload = await readJson<{ ok: boolean; items: ReceiveRecord[] }>(response)
  return payload.items
}

export async function completeRepair(digitizationId: number): Promise<ActionResponse> {
  const response = await request(`${BASE}/digitization/${digitizationId}/repair-complete`, {
    method: 'POST',
  })
  return readJson<ActionResponse>(response)
}

export async function reconcileWall(
  exhibitionId: number,
  planId: string,
  slot: string,
): Promise<ReconcileResult> {
  const query = new URLSearchParams({ plan_id: planId, slot })
  const response = await request(
    `${BASE}/exhibitions/${exhibitionId}/reconcile?${query.toString()}`,
  )
  return readJson<ReconcileResult>(response)
}
