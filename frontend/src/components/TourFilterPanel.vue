<template>
  <aside class="heritage-panel tour-panel" data-testid="tour-filter-panel">
    <div class="panel-head">
      <h3>巡展期限过滤 · 可借作品筛查</h3>
      <span class="tour-hint">按展期与展出地点筛查存量条目，确认可借后即可提交预配</span>
    </div>
    <form class="analysis-form" @submit.prevent="runFilter">
      <label>
        展期起
        <input v-model="periodStart" type="date" data-testid="tour-filter-start" required />
      </label>
      <label>
        展期止
        <input v-model="periodEnd" type="date" data-testid="tour-filter-end" required />
      </label>
      <label>
        展出地点
        <input v-model="venue" placeholder="如：A馆" data-testid="tour-filter-venue" required />
      </label>
      <button class="btn primary" data-testid="tour-filter-submit" type="submit" :disabled="loading">
        {{ loading ? '筛查中…' : '筛查可借作品' }}
      </button>
    </form>

    <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
    <p v-if="notice" class="cross-ref-info">{{ notice }}</p>

    <table v-if="results.length" class="data-table">
      <thead>
        <tr>
          <th>登记编号</th>
          <th>作品名称</th>
          <th>权利类型</th>
          <th>可借状态</th>
          <th>说明</th>
          <th>匹配许可</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in results" :key="item.知识产权ID" :data-testid="`tour-work-${item.作品ID}`">
          <td>{{ item.登记编号 }}</td>
          <td>{{ item.作品名称 }}</td>
          <td>{{ item.权利类型 }}</td>
          <td>
            <span class="chain-status" :data-status="item.可借 ? '已确认' : '草稿'">
              {{ item.可借 ? '可借' : '不可借' }}
            </span>
          </td>
          <td>{{ item.可借 ? '许可覆盖全部展期' : item.原因 }}</td>
          <td>
            <template v-if="item.匹配许可">
              {{ item.匹配许可.许可编号 }}（{{ item.匹配许可.有效期起 }} 至 {{ item.匹配许可.有效期止 }}）
            </template>
            <template v-else>—</template>
          </td>
          <td>
            <button
              v-if="item.可借"
              class="link"
              type="button"
              :data-testid="`tour-preassign-${item.作品ID}`"
              @click="submitPreassign(item)"
            >
              提交预配
            </button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="searched && !errorMessage" class="empty-state">
      该展期与地点下暂无可借作品，可调整巡展期限或展出地点后重试
    </p>
  </aside>
</template>

<script setup lang="ts">
import { ref } from 'vue'

import {
  fetchAvailableWorks,
  submitApplication,
  type TourAvailableWork,
} from '@/api/tour-service'

const periodStart = ref('2026-12-06')
const periodEnd = ref('2026-12-10')
const venue = ref('')
const results = ref<TourAvailableWork[]>([])
const loading = ref(false)
const searched = ref(false)
const errorMessage = ref('')
const notice = ref('')

async function runFilter() {
  loading.value = true
  errorMessage.value = ''
  notice.value = ''
  try {
    const payload = await fetchAvailableWorks(periodStart.value, periodEnd.value, venue.value.trim())
    results.value = payload.items
    searched.value = true
  } catch (error) {
    results.value = []
    errorMessage.value = error instanceof Error ? error.message : '筛查失败'
  } finally {
    loading.value = false
  }
}

async function submitPreassign(item: TourAvailableWork) {
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await submitApplication({
      work_id: item.作品ID,
      venue: venue.value.trim(),
      period_start: periodStart.value,
      period_end: periodEnd.value,
    })
    notice.value = `${item.作品名称}：${result.message}，请到「展览策划」确认排期`
    await runFilter()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '预配提交失败'
  }
}
</script>
