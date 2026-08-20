<template>
  <div class="ops-dashboard">
    <section class="hero">
      <div>
        <div class="eyebrow">PROPERTY ENERGY LEDGER</div>
        <h1>月度能耗运营总览</h1>
        <p>先核数据是否齐全，再看成本、回款和异常待办。净负担只扣实际已收金额。</p>
      </div>
      <div class="hero-actions">
        <el-button type="primary" @click="$router.push('/pilot-analysis')">费用波动拆解</el-button>
        <el-button v-if="canManageBills" @click="$router.push('/meter')">导入供电账单</el-button>
        <el-button v-if="canManageBills" @click="$router.push('/recovery-ledger')">维护用户回款</el-button>
        <el-button v-if="isProjectManager" @click="$router.push('/field-knowledge')">维护现场知识</el-button>
        <el-button type="warning" @click="$router.push('/anomaly-events')">进入排查闭环</el-button>
      </div>
    </section>

    <el-card shadow="never" class="filters">
      <el-form :inline="true">
        <el-form-item label="月份">
          <el-date-picker v-model="recordMonth" type="month" value-format="YYYY-MM-01" placeholder="最新有数据月份" />
        </el-form-item>
        <el-form-item label="小区">
          <el-select v-model="communityId" clearable filterable placeholder="全部小区" style="width: 200px">
            <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item><el-button type="primary" :loading="loading" @click="load">刷新总览</el-button></el-form-item>
      </el-form>
      <div class="as-of">数据月份：<strong>{{ data.record_month || '暂无' }}</strong></div>
    </el-card>

    <template v-if="data.totals">
      <div class="kpi-grid">
        <div class="kpi cost"><span>供电成本</span><strong>¥ {{ money(data.totals.electricity_cost) }}</strong><small>向供电公司支付</small></div>
        <div class="kpi receivable"><span>代收应收</span><strong>¥ {{ money(data.totals.receivable_amount) }}</strong><small>本期应收口径</small></div>
        <div class="kpi received"><span>代收实收</span><strong>¥ {{ money(data.totals.received_amount) }}</strong><small>回款率 {{ data.totals.collection_rate }}%</small></div>
        <div class="kpi outstanding"><span>未收金额</span><strong>¥ {{ money(data.totals.outstanding_amount) }}</strong><small>需跟进回款</small></div>
        <div class="kpi burden"><span>物业净负担</span><strong>¥ {{ money(data.totals.net_burden) }}</strong><small>供电成本 - 实收</small></div>
      </div>

      <div class="alert-strip">
        <div><span>异常排查候选</span><strong>{{ data.totals.open_anomaly_candidates }}</strong></div>
        <div><span>现场待办</span><strong>{{ data.totals.open_todos }}</strong></div>
        <div><span>质量问题</span><strong>{{ data.totals.quality_issue_count }}</strong></div>
        <p>{{ data.definitions?.candidate_boundary }}</p>
      </div>

      <el-card shadow="never" class="community-table">
        <template #header>
          <div class="table-heading"><div><strong>小区月度清单</strong><span>按净负担由高到低</span></div><span>{{ data.communities.length }} COMMUNITIES</span></div>
        </template>
        <el-table :data="data.communities" v-loading="loading" border stripe>
          <el-table-column prop="community_name" label="小区" min-width="130" fixed="left" />
          <el-table-column label="数据覆盖" width="130">
            <template #default="{ row }">
              <el-progress :percentage="row.coverage_rate" :status="row.coverage_rate < 100 ? 'warning' : 'success'" :stroke-width="7" />
              <small>{{ row.meters_with_facts }}/{{ row.active_meters }} 个供电表</small>
            </template>
          </el-table-column>
          <el-table-column prop="consumption_kwh" label="电量(kWh)" width="120" align="right"><template #default="{ row }">{{ number(row.consumption_kwh) }}</template></el-table-column>
          <el-table-column prop="electricity_cost" label="供电成本" width="135" align="right">
            <template #default="{ row }">
              <div>¥ {{ money(row.electricity_cost) }}</div>
              <small class="scope-label">供电边界/独立表口径</small>
            </template>
          </el-table-column>
          <el-table-column label="成本环比" width="100" align="right">
            <template #default="{ row }"><span :class="rateClass(row.cost_mom_pct)">{{ row.cost_mom_pct === null ? (row.cost_comparison_status === 'insufficient_baseline' ? '基期不完整' : '无基期') : `${row.cost_mom_pct}%` }}</span></template>
          </el-table-column>
          <el-table-column prop="receivable_amount" label="应收" width="105" align="right"><template #default="{ row }">¥ {{ money(row.receivable_amount) }}</template></el-table-column>
          <el-table-column prop="received_amount" label="实收" width="105" align="right"><template #default="{ row }">¥ {{ money(row.received_amount) }}</template></el-table-column>
          <el-table-column prop="outstanding_amount" label="未收" width="105" align="right"><template #default="{ row }"><span :class="row.outstanding_amount > 0 ? 'warning-text' : ''">¥ {{ money(row.outstanding_amount) }}</span></template></el-table-column>
          <el-table-column prop="net_burden" label="净负担" width="115" align="right"><template #default="{ row }"><strong>¥ {{ money(row.net_burden) }}</strong></template></el-table-column>
          <el-table-column label="待排查" width="95" align="center"><template #default="{ row }"><el-tag :type="row.open_anomaly_candidates ? 'warning' : 'success'">{{ row.open_anomaly_candidates }}</el-tag></template></el-table-column>
          <el-table-column label="质量" width="90" align="center">
            <template #default="{ row }">
              <el-tooltip :content="qualityDetail(row)" placement="top" :disabled="!row.quality_issue_count">
                <el-tag :type="row.quality_issue_count ? 'danger' : 'success'">{{ row.quality_issue_count }}</el-tag>
              </el-tooltip>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>

    <el-empty v-else-if="!loading" description="暂无月度数据。请先建立小区并导入供电账单。">
      <el-button type="primary" @click="$router.push('/meter')">去导入</el-button>
    </el-empty>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { communityApi, operationsDashboardApi } from '@/api'

const loading = ref(false)
const recordMonth = ref('')
const communityId = ref(null)
const communities = ref([])
const data = ref({})
const currentUser = computed(() => {
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const isProjectManager = computed(() => currentUser.value?.role === 'project_manager')
const canManageBills = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))

const load = async () => {
  loading.value = true
  try {
    const result = await operationsDashboardApi.get({ record_month: recordMonth.value || undefined, community_id: communityId.value || undefined })
    data.value = result.success ? result.data : {}
    if (result.success && !recordMonth.value) recordMonth.value = result.data.record_month
  } finally { loading.value = false }
}
const money = (value) => Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const number = (value) => Number(value || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const rateClass = (value) => value === null ? 'muted' : value > 15 ? 'warning-text' : value < -15 ? 'good-text' : ''
const qualityDetail = (row) => {
  const details = []
  if (row.unmapped_active_meter_count) details.push(`${row.unmapped_active_meter_count} 块供电表尚未映射线路，仍计入总成本，线路归属待补全`)
  if (row.recovery_source_conflict) details.push('新旧代收台账同月并存：采用新台账，旧记录未重复相加')
  if (row.missing_meter_count) details.push(`${row.missing_meter_count} 块已纳入电表缺少本月事实`)
  if (row.previous_missing_meter_count) details.push(`${row.previous_missing_meter_count} 块供电表缺少对比月事实，成本环比暂停计算`)
  return details.length ? details.join('；') : '存在数据质量事实或待复核候选，请进入排查闭环查看'
}

onMounted(async () => {
  const result = await communityApi.list({ page_size: 200 })
  communities.value = result.data || []
  await load()
})
</script>

<style scoped>
.ops-dashboard { color: #142736; }
.hero { display: flex; justify-content: space-between; align-items: flex-end; gap: 28px; padding: 24px 28px; color: #f8fafc; background: linear-gradient(115deg, #102532 0%, #173c49 68%, #145f66 100%); border-left: 6px solid #d97706; }
.eyebrow { color: #f4b65e; font-size: 11px; letter-spacing: .16em; font-weight: 700; }.hero h1 { margin: 6px 0 7px; font-size: 29px; }.hero p { color: #c9d6dc; line-height: 1.6; }.hero-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; }
.filters { margin-top: 14px; border-radius: 0; }.filters :deep(.el-card__body) { display: flex; justify-content: space-between; align-items: center; padding-bottom: 4px; }.as-of { color: #64748b; font-size: 13px; }.as-of strong { color: #183d49; font-family: Consolas, monospace; }
.kpi-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin: 14px 0; }.kpi { padding: 17px; background: #fff; border-top: 4px solid #64748b; box-shadow: 0 1px 4px rgba(15, 38, 51, .08); }.kpi.cost { border-color: #1f6f78; }.kpi.receivable { border-color: #4f6b7a; }.kpi.received { border-color: #16856b; }.kpi.outstanding { border-color: #d97706; }.kpi.burden { border-color: #b42318; }.kpi span,.kpi small { display: block; }.kpi span { color: #64748b; font-size: 12px; }.kpi strong { display: block; margin: 7px 0 5px; font: 700 21px Consolas, monospace; }.kpi small { color: #8997a1; }
.alert-strip { display: flex; align-items: center; gap: 22px; margin-bottom: 14px; padding: 11px 15px; background: #fff7ed; border-left: 4px solid #d97706; }.alert-strip div { display: flex; gap: 7px; }.alert-strip span,.alert-strip p { color: #8a4b11; font-size: 13px; }.alert-strip strong { font-family: Consolas, monospace; }.alert-strip p { margin-left: auto; }
.community-table { border-radius: 0; }.table-heading { display: flex; justify-content: space-between; }.table-heading div span { margin-left: 12px; color: #64748b; font-size: 13px; }.table-heading > span { color: #64748b; font: 12px Consolas, monospace; }
.warning-text { color: #b45309; font-weight: 600; }.good-text { color: #16856b; }.muted { color: #94a3b8; }
.scope-label { color: #7b8b96; font-size: 10px; }
@media (max-width: 1200px) { .kpi-grid { grid-template-columns: repeat(3, 1fr); }.hero { align-items: flex-start; flex-direction: column; }.hero-actions { justify-content: flex-start; } }
@media (max-width: 700px) {
  .hero { gap: 16px; padding: 18px 16px; }
  .hero h1 { font-size: 23px; }
  .hero-actions { display: grid; width: 100%; grid-template-columns: 1fr; }
  .hero-actions :deep(.el-button) { width: 100%; margin-left: 0; }
  .filters :deep(.el-card__body) { align-items: flex-start; flex-direction: column; gap: 8px; }
  .filters :deep(.el-form), .filters :deep(.el-form-item) { width: 100%; margin-right: 0; }
  .filters :deep(.el-select), .filters :deep(.el-date-editor), .filters :deep(.el-button) { width: 100% !important; }
  .kpi-grid { grid-template-columns: 1fr; }
  .alert-strip { align-items: flex-start; flex-wrap: wrap; gap: 8px 16px; }
  .alert-strip p { width: 100%; margin-left: 0; }
  .table-heading div span { display: block; margin: 4px 0 0; }
}
</style>
