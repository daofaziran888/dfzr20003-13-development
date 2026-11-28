<template>
  <section class="page exhibit-page" data-testid="exhibit-delivery">
    <header class="page-head">
      <div>
        <h2>布展素材预览与交付</h2>
        <p class="page-desc">
          按展用数字资源的展陈许可和可展示尺寸核对可交付图版，生成布展素材交付单，
          并跟踪现场领图、安装单与展位收件记录。
        </p>
      </div>
      <div class="page-actions">
        <label class="exhibition-picker">
          <span>展览</span>
          <select v-model.number="exhibitionId" data-testid="exhibition-picker" @change="reloadAll">
            <option v-for="exh in exhibitions" :key="exh.id" :value="exh.id">
              {{ exh.展览主题 }}（{{ exh.登记编号 }}）
            </option>
          </select>
        </label>
        <button class="btn" type="button" data-testid="refresh" @click="reloadAll">刷新核对</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" data-testid="error-message">{{ errorMessage }}</p>

    <div v-if="preview" class="threshold-banner" data-testid="threshold-banner">
      门槛：小展签短边 ≥ {{ preview.门槛.小展签最低短边像素 }}px，
      大墙板短边 ≥ {{ preview.门槛.大墙板最低短边像素 }}px，
      输出尺寸按 {{ preview.门槛.折算ppi }}ppi 折算；列入交付的资源必须持有本场展览的展陈许可。
    </div>

    <!-- ── 素材预览表 ── -->
    <h3 class="section-title">一、展用数字资源预览（许可 × 可展示尺寸）</h3>
    <table class="data-table" data-testid="resource-preview-table">
      <thead>
        <tr>
          <th>登记编号</th>
          <th>资源名称</th>
          <th>分辨率规格</th>
          <th>可展示尺寸</th>
          <th>本场展陈许可</th>
          <th>原片状态</th>
          <th>小展签</th>
          <th>大墙板</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in preview?.资源预览 ?? []" :key="row.数字化资源ID" :data-testid="`resource-${row.数字化资源ID}`">
          <td>{{ row.登记编号 }}</td>
          <td>{{ row.资源名称 }}</td>
          <td>{{ row.分辨率规格 }}</td>
          <td>{{ row.可展示尺寸 }}</td>
          <td>
            <span :class="['badge', row.本场展陈许可 ? 'badge-ok' : 'badge-bad']">
              {{ row.本场展陈许可 ? '已授权' : '缺许可' }}
            </span>
          </td>
          <td>
            <span :class="['badge', row.原片可用 ? 'badge-ok' : 'badge-warn']">
              {{ row.原片可用 ? '可交付' : '修复中' }}
            </span>
          </td>
          <td>
            <template v-if="row.小展签可用">
              <span class="badge badge-ok">可用</span>
            </template>
            <span v-else class="block-reason" :title="row.小展签阻断原因.join('；')">
              {{ row.小展签阻断原因[0] }}
            </span>
          </td>
          <td>
            <template v-if="row.大墙板可用">
              <span class="badge badge-ok">可用</span>
            </template>
            <span v-else class="block-reason" :title="row.大墙板阻断原因.join('；')">
              {{ row.大墙板阻断原因[0] }}
            </span>
          </td>
        </tr>
      </tbody>
    </table>

    <!-- ── 两种布展安排 ── -->
    <h3 class="section-title">二、布展安排方案（同一展览的两种安排）</h3>
    <div class="plan-grid">
      <article
        v-for="plan in preview?.方案预览 ?? []"
        :key="plan.方案编号"
        class="plan-card"
        :data-testid="`plan-${plan.方案编号}`"
        :data-executable="String(plan.可执行)"
      >
        <header class="plan-head">
          <strong>{{ plan.方案编号 }} · {{ plan.方案名称 }}</strong>
          <span :class="['badge', plan.可执行 ? 'badge-ok' : 'badge-warn']">
            {{ plan.可执行 ? '可执行' : '暂不可执行' }}
          </span>
        </header>
        <table class="data-table inner-table">
          <thead>
            <tr><th>展位</th><th>用途</th><th>建议图版</th><th>核对</th></tr>
          </thead>
          <tbody>
            <tr v-for="slot in plan.展位" :key="slot.展位">
              <td>{{ slot.展位 }}</td>
              <td>{{ slot.用途 }}</td>
              <td>
                {{ slot.资源名称 || '—' }}
                <small v-if="slot.分辨率规格">（{{ slot.分辨率规格 }}）</small>
              </td>
              <td>
                <span v-if="slot.可落地" class="badge badge-ok">可落地</span>
                <span v-else class="block-reason" :title="slot.阻断原因.join('；')">
                  {{ slot.阻断原因[0] }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
        <button
          class="btn primary"
          type="button"
          :data-testid="`generate-note-${plan.方案编号}`"
          @click="openNoteModal(plan)"
        >
          按方案生成交付单
        </button>
      </article>
    </div>

    <!-- ── 交付单台账 ── -->
    <h3 class="section-title">三、布展素材交付单（补片产生独立单号）</h3>
    <table class="data-table" data-testid="notes-table">
      <thead>
        <tr><th>单号</th><th>批次</th><th>方案</th><th>状态</th><th>生成时间</th><th>素材明细（编号 / 用途 / 展位 / 尺寸 / 签收）</th></tr>
      </thead>
      <tbody>
        <tr v-for="note in notes" :key="note.id" :data-testid="`note-${note.单号}`">
          <td>{{ note.单号 }}</td>
          <td>第{{ note.批次 }}批</td>
          <td>{{ note.方案编号 }}</td>
          <td>{{ note.状态 }}</td>
          <td>{{ note.生成时间 }}</td>
          <td>
            <ul class="item-list">
              <li v-for="item in note.items" :key="item.素材编号" :data-testid="`note-item-${item.素材编号}`">
                {{ item.素材编号 }}｜{{ item.资源名称 }}｜{{ item.用途 }}｜展位 {{ item.展位 }}
                ｜{{ item.可展示尺寸 }}｜{{ item.签收状态 }}
              </li>
            </ul>
          </td>
        </tr>
        <tr v-if="!notes.length">
          <td colspan="6" class="empty-state">暂无交付单，可在上方方案卡片中生成</td>
        </tr>
      </tbody>
    </table>

    <!-- ── 安装单与收件 ── -->
    <h3 class="section-title">四、现场领图安装单与展位收件</h3>
    <div class="table-toolbar">
      <button class="btn primary" type="button" data-testid="open-request" @click="openRequestModal()">
        现场申请领图
      </button>
    </div>
    <table class="data-table" data-testid="sheets-table">
      <thead>
        <tr>
          <th>安装单号</th><th>素材编号</th><th>展位</th><th>用途</th><th>图版</th>
          <th>可展示尺寸</th><th>领图人</th><th>状态</th><th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="sheet in sheets" :key="sheet.id" :data-testid="`sheet-${sheet.id}`">
          <td>{{ sheet.安装单号 }}</td>
          <td>{{ sheet.素材编号 }}</td>
          <td>{{ sheet.展位 }}</td>
          <td>{{ sheet.用途 }}</td>
          <td>{{ sheet.资源名称 }}</td>
          <td>{{ sheet.可展示尺寸 }}</td>
          <td>{{ sheet.领图人 }}</td>
          <td>
            <span :class="['badge', sheet.状态 === '已收件' ? 'badge-ok' : 'badge-warn']">
              {{ sheet.状态 }}
            </span>
          </td>
          <td>
            <button
              v-if="sheet.状态 !== '已收件'"
              class="link"
              type="button"
              :data-testid="`receive-${sheet.id}`"
              @click="openReceiveModal(sheet)"
            >
              展位收件
            </button>
            <span v-else class="muted-text">{{ sheet.签收人 }} / {{ sheet.签收时间 }}</span>
          </td>
        </tr>
        <tr v-if="!sheets.length">
          <td colspan="9" class="empty-state">暂无领图记录</td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">五、展位收件布展记录（实际图版、尺寸、展位随记录可复查）</h3>
    <table class="data-table" data-testid="receive-table">
      <thead>
        <tr><th>素材编号</th><th>交付单号</th><th>展位</th><th>用途</th><th>实际图版</th><th>实际尺寸</th><th>签收人</th><th>签收时间</th></tr>
      </thead>
      <tbody>
        <tr v-for="record in receiveRecords" :key="record.id" :data-testid="`receive-${record.素材编号}`">
          <td>{{ record.素材编号 }}</td>
          <td>{{ record.交付单号 }}</td>
          <td>{{ record.展位 }}</td>
          <td>{{ record.用途 }}</td>
          <td>{{ record.资源名称 }}</td>
          <td>{{ record.实际尺寸 }}</td>
          <td>{{ record.签收人 }}</td>
          <td>{{ record.签收时间 }}</td>
        </tr>
        <tr v-if="!receiveRecords.length">
          <td colspan="8" class="empty-state">暂无收件记录</td>
        </tr>
      </tbody>
    </table>

    <!-- ── 墙面核对 ── -->
    <h3 class="section-title">六、大墙板墙面核对（采用哪张图 + 历史签收复查）</h3>
    <div class="reconcile-bar">
      <select v-model="reconcilePlanId" data-testid="reconcile-plan">
        <option v-for="plan in preview?.方案预览" :key="plan.方案编号" :value="plan.方案编号">
          {{ plan.方案编号 }}
        </option>
      </select>
      <input v-model="reconcileSlot" placeholder="展位，如 W2" data-testid="reconcile-slot" />
      <button class="btn primary" type="button" data-testid="reconcile-run" @click="runReconcile">核对</button>
      <button class="btn" type="button" data-testid="repair-b" @click="onRepairB">补齐 B 原片</button>
    </div>
    <div v-if="reconcile" class="reconcile-panel" data-testid="reconcile-panel">
      <p>
        展位 <strong>{{ reconcile.展位 }}</strong>（{{ reconcile.用途 }}）原建议资源 ID：
        {{ reconcile.原建议资源ID }}；
        当前建议采用：
        <strong v-if="reconcile.建议采用">
          {{ reconcile.建议采用.资源名称 }}（{{ reconcile.建议采用.登记编号 }}，
          {{ reconcile.建议采用.可展示尺寸 }}）
        </strong>
        <span v-else class="error-text">暂无可上墙图版</span>
      </p>
      <table class="data-table inner-table">
        <thead><tr><th>候选图版</th><th>许可</th><th>分辨率</th><th>原片</th><th>当前可上墙</th><th>阻断原因</th></tr></thead>
        <tbody>
          <tr v-for="candidate in reconcile.候选图版" :key="candidate.数字化资源ID">
            <td>{{ candidate.资源名称 }}<span v-if="candidate.预先核准备选" class="badge badge-info">预先核准</span></td>
            <td>{{ candidate.本场展陈许可 ? '已授权' : '缺许可' }}</td>
            <td>{{ candidate.分辨率规格 }}</td>
            <td>{{ candidate.原片可用 ? '可交付' : '修复中' }}</td>
            <td>
              <span :class="['badge', candidate.当前可上墙 ? 'badge-ok' : 'badge-bad']">
                {{ candidate.当前可上墙 ? '可上墙' : '不可' }}
              </span>
            </td>
            <td>{{ candidate.大墙板阻断原因.join('；') || '—' }}</td>
          </tr>
        </tbody>
      </table>
      <h4>该展位此前签收</h4>
      <ul class="item-list">
        <li v-for="record in reconcile.该展位签收记录" :key="record.素材编号">
          {{ record.素材编号 }}｜{{ record.资源名称 }}｜实际尺寸 {{ record.实际尺寸 }}
          ｜{{ record.签收人 }}｜{{ record.签收时间 }}
        </li>
        <li v-if="!reconcile.该展位签收记录.length" class="empty-state">该展位尚无签收记录</li>
      </ul>
    </div>

    <!-- ── 生成交付单弹窗 ── -->
    <div v-if="noteModal.show" class="modal-backdrop" data-testid="note-modal">
      <form class="modal" @submit.prevent="submitNote">
        <h3>生成布展素材交付单（{{ noteModal.planId }}）</h3>
        <p class="muted-text">仅许可与尺寸都达标的条目会进入交付单，其余条目退回并注明原因。</p>
        <table class="data-table inner-table">
          <thead><tr><th>纳入</th><th>展位</th><th>用途</th><th>资源</th><th>当前核对</th></tr></thead>
          <tbody>
            <tr v-for="(item, index) in noteModal.items" :key="index">
              <td><input v-model="item.checked" type="checkbox" :data-testid="`note-check-${index}`" /></td>
              <td><input v-model="item.展位" /></td>
              <td>{{ item.用途 }}</td>
              <td>{{ item.资源名称 }}</td>
              <td>
                <span v-if="!item.阻断原因.length" class="badge badge-ok">达标</span>
                <span v-else class="block-reason">{{ item.阻断原因.join('；') }}</span>
              </td>
            </tr>
          </tbody>
        </table>
        <div class="page-actions">
          <button class="btn" type="button" @click="noteModal.show = false">取消</button>
          <button class="btn primary" type="submit" data-testid="note-submit">生成交付单</button>
        </div>
      </form>
    </div>

    <!-- ── 领图申请弹窗 ── -->
    <div v-if="requestModal.show" class="modal-backdrop" data-testid="request-modal">
      <form class="modal" @submit.prevent="submitRequest">
        <h3>现场申请领图安装单</h3>
        <label class="create-field">
          <span>领图人</span>
          <input v-model="requestModal.requester" required data-testid="request-requester" />
        </label>
        <label class="create-field">
          <span>布展方案</span>
          <select v-model="requestModal.planId" data-testid="request-plan">
            <option v-for="plan in preview?.方案预览" :key="plan.方案编号" :value="plan.方案编号">
              {{ plan.方案编号 }}
            </option>
          </select>
        </label>
        <label class="create-field">
          <span>展位</span>
          <input v-model="requestModal.slot" required data-testid="request-slot" />
        </label>
        <label class="create-field">
          <span>用途</span>
          <select v-model="requestModal.purpose" data-testid="request-purpose">
            <option value="小展签">小展签</option>
            <option value="大墙板">大墙板</option>
          </select>
        </label>
        <label class="create-field">
          <span>领取图版</span>
          <select v-model.number="requestModal.digitizationId" data-testid="request-resource">
            <option v-for="row in preview?.资源预览" :key="row.数字化资源ID" :value="row.数字化资源ID">
              {{ row.登记编号 }}｜{{ row.资源名称 }}（{{ row.分辨率规格 }}）
            </option>
          </select>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="requestModal.show = false">取消</button>
          <button class="btn primary" type="submit" data-testid="request-submit">提交领图</button>
        </div>
      </form>
    </div>

    <!-- ── 收件弹窗 ── -->
    <div v-if="receiveModal.show" class="modal-backdrop" data-testid="receive-modal">
      <form class="modal" @submit.prevent="submitReceive">
        <h3>展位收件签收</h3>
        <p class="muted-text">
          素材 {{ receiveModal.sheet?.素材编号 }}｜展位 {{ receiveModal.sheet?.展位 }}｜
          图版 {{ receiveModal.sheet?.资源名称 }}｜可展示尺寸 {{ receiveModal.sheet?.可展示尺寸 }}
        </p>
        <label class="create-field">
          <span>签收人</span>
          <input v-model="receiveModal.receiver" required data-testid="receive-receiver" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="receiveModal.show = false">取消</button>
          <button class="btn primary" type="submit" data-testid="receive-submit">确认收件</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  completeRepair,
  createDeliveryNote,
  fetchPreview,
  listDeliveryNotes,
  listInstallationRequests,
  listReceiveRecords,
  receiveMaterial,
  reconcileWall,
  requestInstallation,
} from '@/api/exhibit-delivery'
import { listEntries } from '@/api/backend-service'
import type {
  DeliveryNote,
  InstallationSheet,
  PlanPreview,
  PreviewResult,
  ReceiveRecord,
  ReconcileResult,
  ResourcePreview,
} from '@/domain/exhibit-delivery'

type ExhibitionOption = { id: number; 展览主题: string; 登记编号: string }

const exhibitions = ref<ExhibitionOption[]>([])
const exhibitionId = ref(1)
const preview = ref<PreviewResult | null>(null)
const notes = ref<DeliveryNote[]>([])
const sheets = ref<InstallationSheet[]>([])
const receiveRecords = ref<ReceiveRecord[]>([])
const reconcile = ref<ReconcileResult | null>(null)
const reconcilePlanId = ref('P1')
const reconcileSlot = ref('W2')
const errorMessage = ref('')

const noteModal = reactive({
  show: false,
  planId: '',
  items: [] as Array<{
    digitization_id: number
    用途: '小展签' | '大墙板'
    展位: string
    资源名称: string
    checked: boolean
    阻断原因: string[]
  }>,
})

const requestModal = reactive({
  show: false,
  requester: '',
  planId: 'P2',
  slot: '',
  purpose: '小展签' as '小展签' | '大墙板',
  digitizationId: 4,
})

const receiveModal = reactive({
  show: false,
  sheet: null as InstallationSheet | null,
  receiver: '',
})

function blockersFor(row: ResourcePreview, purpose: '小展签' | '大墙板'): string[] {
  return purpose === '小展签' ? row.小展签阻断原因 : row.大墙板阻断原因
}

function resourceName(id: number): string {
  return preview.value?.资源预览.find((row) => row.数字化资源ID === id)?.资源名称 ?? `资源${id}`
}

async function reloadAll() {
  errorMessage.value = ''
  try {
    preview.value = await fetchPreview(exhibitionId.value)
    reconcilePlanId.value = preview.value.方案预览[0]?.方案编号 ?? 'P1'
    const [noteRows, sheetRows, receiveRows] = await Promise.all([
      listDeliveryNotes(exhibitionId.value),
      listInstallationRequests(exhibitionId.value),
      listReceiveRecords(exhibitionId.value),
    ])
    notes.value = noteRows
    sheets.value = sheetRows
    receiveRecords.value = receiveRows
    reconcile.value = null
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '布展数据加载失败'
  }
}

function openNoteModal(plan: PlanPreview) {
  noteModal.planId = plan.方案编号
  noteModal.items = plan.展位.map((slot) => {
    const row = preview.value?.资源预览.find((item) => item.数字化资源ID === slot.建议资源)
    return {
      digitization_id: slot.建议资源,
      用途: slot.用途,
      展位: slot.展位,
      资源名称: row?.资源名称 ?? `资源${slot.建议资源}`,
      checked: slot.可落地,
      阻断原因: slot.阻断原因,
    }
  })
  noteModal.show = true
}

async function submitNote() {
  const items = noteModal.items
    .filter((item) => item.checked)
    .map(({ digitization_id, 用途, 展位 }) => ({ digitization_id, 用途, 展位 }))
  if (!items.length) {
    errorMessage.value = '请至少勾选一条达标素材'
    return
  }
  try {
    const result = await createDeliveryNote(exhibitionId.value, noteModal.planId, items)
    noteModal.show = false
    await reloadAll()
    if (result.rejected?.length) {
      errorMessage.value = `${result.message}；退回：${result.rejected
        .map((item) => `${resourceName(item.digitization_id)}（${item.阻断原因.join('；')}）`)
        .join('，')}`
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '交付单生成失败'
  }
}

function openRequestModal(prefill?: Partial<typeof requestModal>) {
  Object.assign(requestModal, {
    show: true,
    requester: '',
    planId: prefill?.planId ?? 'P2',
    slot: prefill?.slot ?? '',
    purpose: prefill?.purpose ?? '小展签',
    digitizationId: prefill?.digitizationId ?? 4,
  })
}

async function submitRequest() {
  try {
    const result = await requestInstallation({
      exhibitionId: exhibitionId.value,
      planId: requestModal.planId,
      slot: requestModal.slot,
      purpose: requestModal.purpose,
      digitizationId: requestModal.digitizationId,
      requester: requestModal.requester || '现场布展员',
    })
    requestModal.show = false
    await reloadAll()
    if (!result.ok) errorMessage.value = result.message
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '领图申请失败'
  }
}

function openReceiveModal(sheet: InstallationSheet) {
  receiveModal.sheet = sheet
  receiveModal.receiver = sheet.领图人
  receiveModal.show = true
}

async function submitReceive() {
  if (!receiveModal.sheet) return
  try {
    await receiveMaterial(receiveModal.sheet.id, receiveModal.receiver)
    receiveModal.show = false
    await reloadAll()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '收件失败'
  }
}

async function onRepairB() {
  try {
    const result = await completeRepair(5)
    errorMessage.value = result.message
    await reloadAll()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '修复登记失败'
  }
}

async function runReconcile() {
  try {
    reconcile.value = await reconcileWall(exhibitionId.value, reconcilePlanId.value, reconcileSlot.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '墙面核对失败'
  }
}

onMounted(async () => {
  try {
    const page = await listEntries('exhibition', {})
    exhibitions.value = page.items.map((row) => ({
      id: Number(row.id),
      展览主题: String(row.展览主题 ?? ''),
      登记编号: String(row.登记编号 ?? ''),
    }))
    if (!exhibitions.value.some((item) => item.id === exhibitionId.value) && exhibitions.value.length) {
      exhibitionId.value = exhibitions.value[0].id
    }
  } catch {
    exhibitions.value = [{ id: 1, 展览主题: '默认展览', 登记编号: 'EXHI-0001' }]
  }
  await reloadAll()
})
</script>

<style scoped>
.exhibition-picker {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--muted);
}
.exhibition-picker select,
.reconcile-bar select,
.reconcile-bar input {
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 13px;
}
.threshold-banner {
  background: #f0f5ff;
  border: 1px solid var(--brand);
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px;
  margin-bottom: 14px;
}
.section-title {
  font-size: 15px;
  margin: 20px 0 8px;
  padding-left: 8px;
  border-left: 3px solid var(--brand);
}
.badge {
  display: inline-block;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  white-space: nowrap;
}
.badge-ok { background: #dcfce7; color: #166534; }
.badge-bad { background: #fee2e2; color: #991b1b; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-info { background: #e0e7ff; color: #3730a3; margin-left: 6px; }
.block-reason {
  font-size: 12px;
  color: #b42318;
  cursor: help;
}
.plan-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
  gap: 14px;
}
.plan-card {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.plan-card[data-executable='false'] { border-color: #f59e0b; }
.plan-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.inner-table { font-size: 12px; }
.item-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.table-toolbar { margin-bottom: 8px; }
.reconcile-bar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.reconcile-panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
}
.muted-text { color: var(--muted); font-size: 12px; }
</style>
