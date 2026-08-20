<template>
  <div class="pilot-analysis">
    <section class="hero">
      <div>
        <div class="eyebrow">COST VARIANCE FIRST</div>
        <h1>试点费用波动拆解</h1>
        <p>先回答电费变化来自电量、有效单价还是计费期间，再结合主备切换、设备运行和现场证据推进排查。</p>
      </div>
      <div class="boundary">月度波动只产生待核实线索，不直接认定偷电、漏电或浪费。</div>
    </section>

    <el-card shadow="never" class="filters">
      <el-form :inline="true">
        <el-form-item label="试点小区">
          <el-select v-model="communityId" placeholder="请选择" style="width: 220px" @change="loadAll">
            <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="分析月份">
          <el-date-picker v-model="recordMonth" type="month" value-format="YYYY-MM-01" placeholder="最新有数据月份" />
        </el-form-item>
        <el-form-item><el-button type="primary" :loading="loading" @click="loadAll">重新分析</el-button></el-form-item>
      </el-form>
      <span class="as-of">当前口径：{{ analysis.record_month || '待选择' }}</span>
    </el-card>

    <template v-if="analysis.totals">
      <div class="kpi-grid">
        <div class="kpi"><span>本月线路电费</span><strong>¥ {{ money(analysis.totals.current_cost) }}</strong><small>上月 ¥ {{ money(analysis.totals.previous_cost) }}</small></div>
        <div class="kpi delta"><span>电费变化</span><strong :class="signClass(analysis.totals.cost_change)">{{ signedMoney(analysis.totals.cost_change) }}</strong><small>本月 - 上月</small></div>
        <div class="kpi"><span>电量影响</span><strong>{{ signedMoney(analysis.totals.consumption_effect) }}</strong><small>剔除可计算计费天数后</small></div>
        <div class="kpi"><span>有效单价影响</span><strong>{{ signedMoney(analysis.totals.effective_rate_effect) }}</strong><small>有效单价 = 电费 / 电量</small></div>
        <div class="kpi"><span>计费期间影响</span><strong>{{ signedMoney(analysis.totals.billing_period_effect) }}</strong><small>计费覆盖天数变化</small></div>
        <div class="kpi unresolved"><span>待解释金额</span><strong>{{ signedMoney(analysis.totals.unexplained_cost_change) }}</strong><small>{{ analysis.totals.non_decomposable_line_count }} 条线路无法可靠拆解</small></div>
      </div>

      <el-alert
        :title="reconciliationTitle"
        :description="reconciliationDescription"
        :type="analysis.totals.reconciliation_status === 'balanced' ? 'success' : 'error'"
        :closable="false"
        show-icon
        class="reconciliation-alert"
      />

      <el-card v-if="analysis.totals.non_decomposable_lines?.length" shadow="never" class="panel unresolved-panel">
        <template #header>
          <div class="panel-heading"><div><strong>待解释线路</strong><span>先补账单或核对零电量原因，再判断现场问题</span></div><el-tag type="warning">不做问题定性</el-tag></div>
        </template>
        <div v-for="item in analysis.totals.non_decomposable_lines" :key="item.logical_line_id" class="unresolved-line">
          <div><strong>{{ item.line_name }}</strong><span>{{ item.line_code }} · 电费变化 {{ signedMoney(item.cost_change) }}</span></div>
          <p>{{ item.reasons?.join('；') || '拆解所需事实不足，需人工复核。' }}</p>
        </div>
      </el-card>

      <el-card shadow="never" class="panel">
        <template #header>
          <div class="panel-heading"><div><strong>逻辑线路费用拆解</strong><span>主备表保留明细，分析时按供电组合合计</span></div><el-tag type="warning">切换背景不强行折算金额</el-tag></div>
        </template>
        <el-table :data="analysis.lines" border stripe v-loading="loading" row-key="logical_line_id">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="expand-grid">
                <section>
                  <h4>本月物理电表明细</h4>
                  <el-table :data="row.current.physical_meters" size="small" border>
                    <el-table-column prop="supply_role" label="角色" width="90"><template #default="{ row: meter }">{{ roleText(meter.supply_role) }}</template></el-table-column>
                    <el-table-column prop="meter_no" label="电表" min-width="130" />
                    <el-table-column prop="consumption_kwh" label="电量(kWh)" width="120" align="right"><template #default="{ row: meter }">{{ value(meter.consumption_kwh) }}</template></el-table-column>
                    <el-table-column prop="electricity_cost" label="电费" width="110" align="right"><template #default="{ row: meter }">¥ {{ money(meter.electricity_cost) }}</template></el-table-column>
                    <el-table-column prop="quality_status" label="质量" width="110"><template #default="{ row: meter }"><el-tag :type="meter.quality_status === 'valid' ? 'success' : 'warning'">{{ meter.quality_status }}</el-tag></template></el-table-column>
                  </el-table>
                </section>
                <section>
                  <h4>线路设备与运行知识</h4>
                  <div v-if="row.equipment.length" class="equipment-list">
                    <div v-for="item in row.equipment" :key="item.id" class="equipment-item">
                      <strong>{{ item.name }}</strong><span>{{ item.equipment_type }} · {{ item.quantity }}{{ item.unit }}</span>
                      <small>季节性：{{ item.seasonal_pattern || '待补' }}；运行：{{ item.operating_mode || '待补' }}</small>
                    </div>
                  </div>
                  <el-empty v-else description="尚未登记线路设备" :image-size="48" />
                </section>
              </div>
              <div class="switch-note"><strong>主备切换解释：</strong>{{ row.switch_context.monthly_interpretation }}<span v-if="row.switch_context.recorded_events?.length">（已登记 {{ row.switch_context.recorded_events.length }} 次）</span></div>
            </template>
          </el-table-column>
          <el-table-column prop="line_name" label="逻辑线路" min-width="170" fixed="left">
            <template #default="{ row }"><strong>{{ row.line_name }}</strong><small class="line-code">{{ row.line_code }} · {{ row.source_type === 'supply_group' ? '主备组合' : row.source_type === 'standalone_meter' ? '独立电表' : '未绑定' }}</small></template>
          </el-table-column>
          <el-table-column label="本月 / 上月电量" min-width="150" align="right"><template #default="{ row }">{{ value(row.current.consumption_kwh) }}<br><small>{{ value(row.previous.consumption_kwh) }} kWh</small></template></el-table-column>
          <el-table-column label="本月 / 上月电费" min-width="145" align="right"><template #default="{ row }"><strong>¥ {{ money(row.current.electricity_cost) }}</strong><br><small>¥ {{ money(row.previous.electricity_cost) }}</small></template></el-table-column>
          <el-table-column label="电费变化" width="125" align="right"><template #default="{ row }"><span :class="signClass(row.variance.cost_change)">{{ signedMoney(row.variance.cost_change) }}</span></template></el-table-column>
          <el-table-column label="电量影响" width="125" align="right"><template #default="{ row }">{{ effect(row.variance.consumption_effect) }}</template></el-table-column>
          <el-table-column label="单价影响" width="125" align="right"><template #default="{ row }">{{ effect(row.variance.effective_rate_effect) }}</template></el-table-column>
          <el-table-column label="期间影响" width="125" align="right"><template #default="{ row }">{{ effect(row.variance.billing_period_effect) }}</template></el-table-column>
          <el-table-column label="优先核对" min-width="140"><template #default="{ row }"><el-tag :type="row.variance.decomposition_status === 'complete' ? 'primary' : 'warning'">{{ driverLabel(row.variance.primary_driver) }}</el-tag><small class="status-note">{{ statusLabel(row.variance.decomposition_status) }}</small></template></el-table-column>
        </el-table>
      </el-card>
    </template>

    <el-card v-if="recovery.totals" shadow="never" class="panel recovery-panel">
      <template #header><div class="panel-heading"><div><strong>代收代付与电量差额</strong><span>一块供电结算表只计一次；应收与实际回款分开</span></div><el-button v-if="canManageRecovery" plain @click="openRecoveryLedger">查看台账</el-button></div></template>
      <div class="recovery-grid">
        <div><span>供电总表电量</span><strong>{{ value(recovery.totals.supply_consumption_kwh) }} kWh</strong></div>
        <div><span>用户内部表电量</span><strong>{{ value(recovery.totals.internal_consumption_kwh) }} kWh</strong></div>
        <div><span>待解释差额</span><strong>{{ value(recovery.totals.unexplained_gap_kwh) }} kWh</strong></div>
        <div><span>应收 / 实收</span><strong>¥ {{ money(recovery.totals.receivable_amount) }} / {{ money(recovery.totals.received_amount) }}</strong></div>
        <div><span>未回款</span><strong>¥ {{ money(recovery.totals.outstanding_amount) }}</strong></div>
        <div><span>物业净负担</span><strong>¥ {{ money(recovery.totals.property_net_burden) }}</strong></div>
      </div>
      <el-alert :title="recovery.boundary" type="info" :closable="false" show-icon />
    </el-card>

    <el-empty v-if="!loading && !analysis.totals" description="尚无可分析的逻辑线路，请先建立现场知识并绑定电表。">
      <el-button type="primary" @click="$router.push('/field-knowledge')">建立逻辑线路</el-button>
    </el-empty>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { communityApi, pilotAnalysisApi, recoveryLedgerApi } from '@/api'

const router = useRouter()
const loading = ref(false)
const communities = ref([])
const communityId = ref(null)
const recordMonth = ref('')
const analysis = ref({})
const recovery = ref({})
const currentUser = computed(() => {
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const canManageRecovery = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))
const reconciliationTitle = computed(() => analysis.value.totals?.reconciliation_status === 'balanced'
  ? '费用变化已完成金额对账'
  : '费用变化尚未对平，请停止下结论并复核数据')
const reconciliationDescription = computed(() => {
  const totals = analysis.value.totals
  if (!totals) return ''
  return `电量影响 ${signedMoney(totals.consumption_effect)} + 单价影响 ${signedMoney(totals.effective_rate_effect)} + 期间影响 ${signedMoney(totals.billing_period_effect)} + 待解释金额 ${signedMoney(totals.unexplained_cost_change)} + 分位尾差 ${signedMoney(totals.rounding_residual)} = 实际变化 ${signedMoney(totals.cost_change)}`
})

const openRecoveryLedger = () => {
  router.push({
    path: '/recovery-ledger',
    query: {
      community_id: communityId.value || undefined,
      record_month: recordMonth.value || analysis.value.record_month || undefined,
    },
  })
}

const loadAll = async () => {
  if (!communityId.value) return
  loading.value = true
  try {
    const params = { community_id: communityId.value, record_month: recordMonth.value || undefined }
    const [costResult, recoveryResult] = await Promise.all([
      pilotAnalysisApi.costVariance(params), recoveryLedgerApi.overview(params)
    ])
    analysis.value = costResult.data || {}
    recovery.value = recoveryResult.data || {}
    if (!recordMonth.value && analysis.value.record_month) recordMonth.value = analysis.value.record_month
  } finally { loading.value = false }
}
const money = (number) => Number(number || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const value = (number) => number === null || number === undefined ? '待补' : Number(number).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const signedMoney = (number) => `${Number(number || 0) >= 0 ? '+' : '-'}¥ ${money(Math.abs(Number(number || 0)))}`
const effect = (number) => number === null || number === undefined ? '待补日期' : signedMoney(number)
const signClass = (number) => Number(number || 0) > 0 ? 'increase' : Number(number || 0) < 0 ? 'decrease' : ''
const roleText = (role) => ({ primary: '主供', backup: '备供', standalone: '独立' }[role] || role)
const driverLabel = (value) => ({ consumption: '电量/强度', effective_rate: '有效单价', billing_period: '计费期间', insufficient_data: '先补数据' }[value] || value)
const statusLabel = (value) => ({ complete: '三项可拆解', billing_period_unavailable: '期间影响未单列', insufficient_data: '基期不足' }[value] || value)

onMounted(async () => {
  const result = await communityApi.list({ page_size: 200 })
  communities.value = result.data || []
  if (communities.value.length) communityId.value = communities.value[0].id
  await loadAll()
})
</script>

<style scoped>
.pilot-analysis { color: #132b37; }.hero { display: flex; justify-content: space-between; align-items: flex-end; gap: 30px; padding: 24px 28px; color: white; background: linear-gradient(120deg,#102733,#15444c 70%,#176c68); border-left: 6px solid #e49a24; }.eyebrow { color: #f6bd68; font-size: 11px; font-weight: 700; letter-spacing: .18em; }.hero h1 { margin: 6px 0 8px; font-size: 29px; }.hero p { max-width: 790px; color: #cbdadd; line-height: 1.7; }.boundary { max-width: 360px; padding: 12px 14px; color: #fff6e8; background: rgba(4,20,25,.32); border-left: 3px solid #f6bd68; line-height: 1.6; }.filters { margin-top: 14px; border-radius: 0; }.filters :deep(.el-card__body) { display: flex; justify-content: space-between; align-items: center; padding-bottom: 4px; }.as-of { color: #657681; font-size: 13px; font-family: Consolas, monospace; }.kpi-grid { display: grid; grid-template-columns: repeat(6,1fr); gap: 12px; margin: 14px 0; }.kpi { padding: 16px; background: white; border-top: 4px solid #2b6d75; box-shadow: 0 1px 4px rgba(15,40,50,.08); }.kpi.delta { border-color: #d97706; }.kpi.unresolved { border-color: #b42318; }.kpi span,.kpi small { display: block; color: #71808a; font-size: 12px; }.kpi strong { display: block; margin: 8px 0 5px; font: 700 20px Consolas, monospace; }.increase { color: #b45309; font-weight: 700; }.decrease { color: #168064; font-weight: 700; }.reconciliation-alert { margin-bottom: 14px; }.panel { margin-top: 14px; border-radius: 0; }.panel-heading { display: flex; justify-content: space-between; align-items: center; }.panel-heading div span { margin-left: 12px; color: #687985; font-size: 13px; }.unresolved-panel { border-left: 4px solid #d97706; }.unresolved-line { display: grid; grid-template-columns: minmax(210px,.8fr) 2fr; gap: 18px; padding: 12px 0; border-bottom: 1px solid #e5eaed; }.unresolved-line:last-child { border-bottom: 0; }.unresolved-line span { display: block; margin-top: 4px; color: #9a5b11; font: 12px Consolas, monospace; }.unresolved-line p { margin: 0; color: #5f6f79; line-height: 1.6; }.line-code,.status-note { display: block; margin-top: 4px; color: #8997a0; font-size: 11px; }.expand-grid { display: grid; grid-template-columns: 1.2fr .8fr; gap: 18px; padding: 12px 28px; background: #f7fafb; }.expand-grid h4 { margin-bottom: 10px; }.equipment-list { display: grid; gap: 8px; }.equipment-item { padding: 9px 11px; background: white; border-left: 3px solid #2d7880; }.equipment-item span,.equipment-item small { display: block; margin-top: 3px; color: #687985; }.switch-note { margin: 8px 28px 15px; padding: 10px 12px; background: #fff8ed; color: #805119; border-left: 3px solid #e49a24; }.recovery-grid { display: grid; grid-template-columns: repeat(3,1fr); gap: 1px; margin-bottom: 14px; background: #dbe3e7; }.recovery-grid div { padding: 14px; background: #f8fafb; }.recovery-grid span { display: block; color: #6b7b85; font-size: 12px; }.recovery-grid strong { display: block; margin-top: 6px; font: 700 18px Consolas, monospace; }
@media (max-width: 1100px) { .kpi-grid { grid-template-columns: repeat(3,1fr); }.hero { align-items: flex-start; flex-direction: column; }.expand-grid { grid-template-columns: 1fr; } }
@media (max-width: 700px) { .hero { padding: 18px 16px; }.hero h1 { font-size: 23px; }.boundary { max-width: none; }.filters :deep(.el-card__body) { align-items: flex-start; flex-direction: column; }.filters :deep(.el-form),.filters :deep(.el-form-item),.filters :deep(.el-select),.filters :deep(.el-date-editor),.filters :deep(.el-button) { width: 100% !important; }.kpi-grid,.recovery-grid,.unresolved-line { grid-template-columns: 1fr; }.panel-heading { align-items: flex-start; gap: 8px; flex-direction: column; }.panel-heading div span { display: block; margin: 4px 0 0; } }
</style>
