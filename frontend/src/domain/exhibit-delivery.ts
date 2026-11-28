/** 布展素材交付领域类型，字段与后端 services/exhibit_delivery.py 保持一致。 */

export type Purpose = '小展签' | '大墙板'

export type ResourcePreview = {
  数字化资源ID: number
  登记编号: string
  资源名称: string
  资源类型: string
  分辨率规格: string
  分辨率宽: number
  分辨率高: number
  短边像素: number
  可展示尺寸: string
  展陈许可展览: number[]
  原片可用: boolean
  授权状态: string
  status: string
  本场展陈许可: boolean
  小展签可用: boolean
  大墙板可用: boolean
  小展签阻断原因: string[]
  大墙板阻断原因: string[]
}

export type PlanSlot = {
  展位: string
  用途: Purpose
  建议资源: number
  资源名称?: string
  分辨率规格?: string
  阻断原因: string[]
  可落地: boolean
}

export type PlanPreview = {
  方案编号: string
  方案名称: string
  可执行: boolean
  展位: PlanSlot[]
}

export type PreviewResult = {
  ok: boolean
  展览: {
    id: number
    展览主题: string
    登记编号: string
    展出地点: string
    展期起止: string
  }
  资源预览: ResourcePreview[]
  方案预览: PlanPreview[]
  门槛: { 小展签最低短边像素: number; 大墙板最低短边像素: number; 折算ppi: number }
}

export type DeliveryItemInput = {
  digitization_id: number
  用途: Purpose
  展位: string
}

export type DeliveryNoteItem = {
  素材编号: string
  数字化资源ID: number
  登记编号: string
  资源名称: string
  用途: Purpose
  展位: string
  分辨率规格: string
  可展示尺寸: string
  签收状态: string
}

export type DeliveryNote = {
  id: number
  单号: string
  展览ID: number
  展览主题: string
  方案编号: string
  批次: number
  状态: string
  生成时间: string
  items: DeliveryNoteItem[]
}

export type DeliveryNoteResult = {
  ok: boolean
  message: string
  entry?: DeliveryNote
  rejected?: (DeliveryItemInput & { 阻断原因: string[] })[]
}

export type InstallationSheet = {
  id: number
  安装单号: string
  展览ID: number
  方案编号: string
  交付单号: string
  素材编号: string
  展位: string
  用途: Purpose
  数字化资源ID: number
  登记编号: string
  资源名称: string
  分辨率规格: string
  可展示尺寸: string
  领图人: string
  状态: string
  申请时间: string
  签收人?: string
  签收时间?: string
}

export type ReceiveRecord = {
  id: number
  安装单号: string
  交付单号: string
  素材编号: string
  展览ID: number
  展位: string
  用途: Purpose
  数字化资源ID: number
  登记编号: string
  资源名称: string
  实际尺寸: string
  分辨率规格: string
  签收人: string
  签收时间: string
}

export type ReconcileResult = {
  ok: boolean
  展位: string
  用途: string
  原建议资源ID: number
  建议采用: (ResourcePreview & { 预先核准备选: boolean; 当前可上墙: boolean }) | null
  候选图版: (ResourcePreview & { 预先核准备选: boolean; 当前可上墙: boolean })[]
  该展位安装单: InstallationSheet[]
  该展位签收记录: ReceiveRecord[]
}

export type ActionResponse = { ok: boolean; message: string; detail?: string }
