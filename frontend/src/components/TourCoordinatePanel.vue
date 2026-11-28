<template>
  <aside class="heritage-panel tour-panel" data-testid="tour-coordinate-panel">
    <div class="panel-head">
      <h3>巡展许可协调 · 预配确认 / 改档 / 回执回查</h3>
      <button class="link" type="button" @click="reloadAll">刷新</button>
    </div>

    <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
    <p v-if="notice" class="cross-ref-info">{{ notice }}</p>

    <h4 class="tour-section-title">预配申请（同一件实物不能同时确认给展期重叠的两家馆）</h4>
    <table class="data-table">
      <thead>
        <tr>
          <th>申请编号</th>
          <th>作品</th>
          <th>申请馆</th>
          <th>展期</th>
          <th>许可编号</th>
          <th>状态</th>
          <th>改档记录</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="app in applications" :key="app.id" :data-testid="`tour-app-${app.id}`">
          <td>{{ app.申请编号 }}</td>
          <td>{{ app.作品名称 }}</td>
          <td>{{ app.申请馆 }}</td>
          <td>{{ app.展期起 }} 至 {{ app.展期止 }}</td>
          <td>{{ app.许可编号 }}</td>
          <td>
            <span class="chain-status" :data-status="app.状态 === '已确认' ? '已确认' : '待确认'">
              {{ app.状态 }}
            </span>
          </td>
          <td>{{ app.改档记录.length ? `${app.改档记录.length} 次` : '—' }}</td>
          <td class="row-actions">
            <template v-if="app.状态 === '已受理'">
              <button
                class="link"
                type="button"
                :data-testid="`tour-confirm-${app.id}`"
                @click="confirm(app)"
              >
                确认排期
              </button>
              <button
                class="link"
                type="button"
                :data-testid="`tour-modify-${app.id}`"
                @click="openModify(app)"
              >
                改档
              </button>
            </template>
            <span v-else>已生成回执</span>
          </td>
        </tr>
        <tr v-if="!applications.length">
          <td colspan="8" class="empty-state">暂无预配申请，可先在「知识产权」筛查可借作品并提交预配</td>
        </tr>
      </tbody>
    </table>

    <form v-if="modifyTarget" class="analysis-form" data-testid="tour-modify-form" @submit.prevent="submitModify">
      <span class="tour-modify-title">
        改档申请 {{ modifyTarget.申请编号 }}（{{ modifyTarget.作品名称 }}，原 {{ modifyTarget.申请馆 }}
        {{ modifyTarget.展期起 }} 至 {{ modifyTarget.展期止 }}）
      </span>
      <label>
        新展期起
        <input v-model="modifyForm.new_period_start" type="date" data-testid="tour-modify-start" />
      </label>
      <label>
        新展期止
        <input v-model="modifyForm.new_period_end" type="date" data-testid="tour-modify-end" />
      </label>
      <label>
        新申请馆
        <input v-model="modifyForm.new_venue" placeholder="留空则不变" data-testid="tour-modify-venue" />
      </label>
      <label>
        改档原因
        <input v-model="modifyForm.reason" placeholder="如：档期冲突顺延" data-testid="tour-modify-reason" />
      </label>
      <button class="btn primary" data-testid="tour-modify-submit" type="submit">确认改档</button>
      <button class="btn ghost" type="button" @click="modifyTarget = null">取消</button>
    </form>

    <h4 class="tour-section-title">巡展许可（变更不改写已签收回执）</h4>
    <table class="data-table">
      <thead>
        <tr>
          <th>许可编号</th>
          <th>作品</th>
          <th>指定地点</th>
          <th>有效期</th>
          <th>状态</th>
          <th>变更记录</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="lic in licenses" :key="lic.id" :data-testid="`tour-license-${lic.id}`">
          <td>{{ lic.许可编号 }}</td>
          <td>{{ lic.作品名称 }}</td>
          <td>{{ lic.指定地点 }}</td>
          <td>{{ lic.有效期起 }} 至 {{ lic.有效期止 }}</td>
          <td>{{ lic.状态 }}</td>
          <td>{{ lic.变更记录.length ? `${lic.变更记录.length} 次` : '—' }}</td>
          <td>
            <button
              class="link"
              type="button"
              :data-testid="`tour-license-change-${lic.id}`"
              @click="openLicenseChange(lic)"
            >
              变更许可
            </button>
          </td>
        </tr>
        <tr v-if="!licenses.length">
          <td colspan="7" class="empty-state">暂无巡展许可</td>
        </tr>
      </tbody>
    </table>

    <form v-if="licenseTarget" class="analysis-form" data-testid="tour-license-form" @submit.prevent="submitLicenseChange">
      <span class="tour-modify-title">
        变更许可 {{ licenseTarget.许可编号 }}（原 {{ licenseTarget.指定地点 }}
        {{ licenseTarget.有效期起 }} 至 {{ licenseTarget.有效期止 }}）
      </span>
      <label>
        新有效期起
        <input v-model="licenseForm.new_valid_start" type="date" data-testid="tour-license-start" />
      </label>
      <label>
        新有效期止
        <input v-model="licenseForm.new_valid_end" type="date" data-testid="tour-license-end" />
      </label>
      <label>
        变更说明
        <input v-model="licenseForm.note" placeholder="如：配合改档顺延" data-testid="tour-license-note" />
      </label>
      <button class="btn primary" data-testid="tour-license-submit" type="submit">确认变更</button>
      <button class="btn ghost" type="button" @click="licenseTarget = null">取消</button>
    </form>

    <h4 class="tour-section-title">许可回执回查（签发时快照，凭此核对实际展出日期）</h4>
    <form class="analysis-form" @submit.prevent="loadReceipts">
      <label>
        展出地点
        <input v-model="receiptVenue" placeholder="如：A馆，留空查全部" data-testid="tour-receipt-venue" />
      </label>
      <button class="btn" data-testid="tour-receipt-query" type="submit">回查回执</button>
    </form>
    <table class="data-table">
      <thead>
        <tr>
          <th>回执编号</th>
          <th>作品</th>
          <th>展出地点</th>
          <th>实际覆盖展期</th>
          <th>来源许可</th>
          <th>签收状态</th>
          <th>签发时间</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="receipt in receipts" :key="receipt.id" :data-testid="`tour-receipt-${receipt.id}`">
          <td>{{ receipt.回执编号 }}</td>
          <td>{{ receipt.作品名称 }}</td>
          <td>{{ receipt.展出地点 }}</td>
          <td>{{ receipt.实际覆盖起 }} 至 {{ receipt.实际覆盖止 }}</td>
          <td>{{ receipt.来源许可编号 }}</td>
          <td>{{ receipt.签收状态 }}</td>
          <td>{{ receipt.签发时间 }}</td>
        </tr>
        <tr v-if="!receipts.length">
          <td colspan="7" class="empty-state">暂无许可回执</td>
        </tr>
      </tbody>
    </table>
  </aside>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  changeLicense,
  confirmApplication,
  fetchApplications,
  fetchLicenses,
  fetchReceipts,
  modifyApplication,
  type TourApplication,
  type TourLicense,
  type TourReceipt,
} from '@/api/tour-service'

const applications = ref<TourApplication[]>([])
const licenses = ref<TourLicense[]>([])
const receipts = ref<TourReceipt[]>([])
const receiptVenue = ref('')
const errorMessage = ref('')
const notice = ref('')

const modifyTarget = ref<TourApplication | null>(null)
const modifyForm = ref({
  new_period_start: '',
  new_period_end: '',
  new_venue: '',
  reason: '',
})

const licenseTarget = ref<TourLicense | null>(null)
const licenseForm = ref({
  new_valid_start: '',
  new_valid_end: '',
  note: '',
})

function showError(error: unknown, fallback: string) {
  errorMessage.value = error instanceof Error ? error.message : fallback
}

async function loadApplications() {
  const payload = await fetchApplications()
  applications.value = payload.items
}

async function loadLicenses() {
  const payload = await fetchLicenses()
  licenses.value = payload.items
}

async function loadReceipts() {
  const payload = await fetchReceipts(receiptVenue.value.trim())
  receipts.value = payload.items
}

async function reloadAll() {
  errorMessage.value = ''
  try {
    await Promise.all([loadApplications(), loadLicenses(), loadReceipts()])
  } catch (error) {
    showError(error, '巡展数据读取失败')
  }
}

async function confirm(app: TourApplication) {
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await confirmApplication(app.id)
    notice.value = result.message
    await reloadAll()
  } catch (error) {
    showError(error, '确认失败')
  }
}

function openModify(app: TourApplication) {
  licenseTarget.value = null
  modifyTarget.value = app
  modifyForm.value = { new_period_start: '', new_period_end: '', new_venue: '', reason: '' }
}

async function submitModify() {
  if (!modifyTarget.value) return
  errorMessage.value = ''
  notice.value = ''
  const payload: Record<string, string> = {}
  if (modifyForm.value.new_period_start) payload.new_period_start = modifyForm.value.new_period_start
  if (modifyForm.value.new_period_end) payload.new_period_end = modifyForm.value.new_period_end
  if (modifyForm.value.new_venue.trim()) payload.new_venue = modifyForm.value.new_venue.trim()
  if (modifyForm.value.reason.trim()) payload.reason = modifyForm.value.reason.trim()
  try {
    const result = await modifyApplication(modifyTarget.value.id, payload)
    notice.value = result.message
    modifyTarget.value = null
    await reloadAll()
  } catch (error) {
    showError(error, '改档失败')
  }
}

function openLicenseChange(lic: TourLicense) {
  modifyTarget.value = null
  licenseTarget.value = lic
  licenseForm.value = { new_valid_start: '', new_valid_end: '', note: '' }
}

async function submitLicenseChange() {
  if (!licenseTarget.value) return
  errorMessage.value = ''
  notice.value = ''
  const payload: Record<string, string> = {}
  if (licenseForm.value.new_valid_start) payload.new_valid_start = licenseForm.value.new_valid_start
  if (licenseForm.value.new_valid_end) payload.new_valid_end = licenseForm.value.new_valid_end
  if (licenseForm.value.note.trim()) payload.note = licenseForm.value.note.trim()
  try {
    const result = await changeLicense(licenseTarget.value.id, payload)
    notice.value = result.message
    licenseTarget.value = null
    await reloadAll()
  } catch (error) {
    showError(error, '许可变更失败')
  }
}

onMounted(reloadAll)
</script>
