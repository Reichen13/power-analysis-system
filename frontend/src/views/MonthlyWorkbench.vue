<template>
  <div class="month-desk">
    <section class="desk-hero">
      <div class="hero-copy">
        <div class="eyebrow">MONTHLY ENERGY CONTROL DESK</div>
        <h1>本月工作台</h1>
        <p>{{ roleGuidance }}</p>
        <div class="scope-pills">
          <span>{{ selectedCommunity?.name || '请选择小区' }}</span>
          <span>{{ monthLabel }}</span>
          <span>{{ roleLabel }}</span>
        </div>
      </div>
      <div class="cycle-stamp" aria-label="当前工作周期">
        <small>WORK CYCLE</small>
        <strong>{{ monthCode }}</strong>
        <span>先处理阻断，再进入分析</span>
      </div>
    </section>

    <section class="scope-bar">
      <div class="scope-heading">
        <span>01 / 选择工作范围</span>
        <strong>一个小区 · 一个自然月</strong>
      </div>
      <el-select
        v-model="communityId"
        filterable
        placeholder="选择小区"
        class="scope-control"
        :loading="communitiesLoading"
        :disabled="communitiesLoading || !communities.length"
        @change="load"
      >
        <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
      </el-select>
      <el-date-picker
        v-model="recordMonth"
        type="month"
        value-format="YYYY-MM-01"
        placeholder="选择月份"
        class="scope-control"
        @change="load"
      />
      <el-button type="primary" :loading="loading" :disabled="!communityId" @click="load">重新核对本月状态</el-button>
      <div class="scope-state" :class="overallState.className">
        <i></i>
        <span>{{ overallState.label }}</span>
      </div>
    </section>

    <el-alert
      v-if="pageMessage"
      :title="pageMessage"
      type="warning"
      :closable="false"
      show-icon
      class="page-alert"
    />

    <section v-loading="loading" class="workflow-panel">
      <div class="section-title">
        <div>
          <span>02 / 本月主线</span>
          <h2>不用学习全部菜单，按六步完成月度工作</h2>
        </div>
        <div class="legend">
          <span class="complete">事实齐全</span>
          <span class="ready">可继续</span>
          <span class="attention">待处理</span>
          <span class="blocked">被阻断</span>
        </div>
      </div>

      <div class="workflow-rail">
        <article
          v-for="(step, index) in workflowSteps"
          :key="step.number"
          class="workflow-step"
          :class="step.status"
          :style="{ '--delay': `${index * 55}ms` }"
        >
          <div class="step-index">{{ step.number }}</div>
          <div class="step-body">
            <div class="step-heading">
              <h3>{{ step.title }}</h3>
              <span class="state-chip">{{ step.stateLabel }}</span>
            </div>
            <p>{{ step.detail }}</p>
            <button type="button" class="step-action" :disabled="!step.to" @click="go(step.to)">
              {{ step.action }}
              <span aria-hidden="true">→</span>
            </button>
          </div>
        </article>
      </div>

      <div class="truth-note">
        <strong>状态边界</strong>
        <span>“可继续”代表系统具备分析条件，不代表原因已经确认；第六步目前只判断能否开始月结复核，系统尚未保存正式月结审批。</span>
      </div>
    </section>

    <section class="desk-grid">
      <div class="facts-panel">
        <div class="section-title compact">
          <div>
            <span>03 / 本月事实</span>
            <h2>先看账与量，再看候选</h2>
          </div>
        </div>
        <div class="fact-grid">
          <div class="fact cost">
            <span>供电成本</span>
            <strong>¥ {{ money(focusRow?.electricity_cost) }}</strong>
            <small>供电边界与独立结算表口径</small>
          </div>
          <div class="fact delta">
            <span>成本环比</span>
            <strong>{{ rate(focusRow?.cost_mom_pct) }}</strong>
            <small>{{ focusRow?.cost_comparison_status === 'complete' ? '本月与对比月均完整' : '基期不足时不计算' }}</small>
          </div>
          <div class="fact recovery">
            <span>应收 / 实收</span>
            <strong>¥ {{ money(focusRow?.receivable_amount) }}</strong>
            <small>实收 ¥ {{ money(focusRow?.received_amount) }}</small>
          </div>
          <div class="fact outstanding">
            <span>未回款</span>
            <strong>¥ {{ money(focusRow?.outstanding_amount) }}</strong>
            <small>应收与实际到账分开</small>
          </div>
          <div class="fact burden">
            <span>物业净负担</span>
            <strong>¥ {{ money(focusRow?.net_burden) }}</strong>
            <small>供电成本 - 本月实收</small>
          </div>
          <div class="fact candidate">
            <span>现场待办</span>
            <strong>{{ focusRow?.open_todos || 0 }}</strong>
            <small>候选不是责任认定</small>
          </div>
        </div>
      </div>

      <aside class="attention-panel">
        <div class="section-title compact inverse">
          <div>
            <span>04 / 现在先做什么</span>
            <h2>{{ actionItems.length ? `${actionItems.length} 项需要处理` : '本月暂无明确阻断' }}</h2>
          </div>
        </div>
        <div v-if="actionItems.length" class="action-list">
          <button v-for="item in actionItems" :key="item.title" type="button" @click="go(item.to)">
            <span class="action-mark">{{ item.mark }}</span>
            <span><strong>{{ item.title }}</strong><small>{{ item.detail }}</small></span>
            <b>→</b>
          </button>
        </div>
        <div v-else class="all-clear">
          <strong>READY FOR REVIEW</strong>
          <p>基础事实没有明确阻断。继续解释费用变化，并由能耗管理员决定是否进入月结复核。</p>
        </div>
      </aside>
    </section>

    <section class="quick-strip">
      <div>
        <span>常用操作</span>
        <strong>{{ isProjectManager ? '只显示授权小区的现场协作入口' : '完整能力仍保留在高级功能中' }}</strong>
      </div>
      <el-button v-for="item in quickActions" :key="item.label" @click="go(item.to)">{{ item.label }}</el-button>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  anomalyEventApi,
  communityApi,
  operationsDashboardApi,
  pilotAnalysisApi,
  recoveryLedgerApi
} from '@/api'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const communitiesLoading = ref(false)
const communities = ref([])
const communityId = ref(null)
const recordMonth = ref('')
const overview = ref({})
const costVariance = ref({})
const recovery = ref({})
const anomaly = ref({})
const detailErrors = ref({})
const pageMessage = ref('')

const currentUser = computed(() => {
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const isProjectManager = computed(() => currentUser.value?.role === 'project_manager')
const canManageBills = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))
const canEditFieldKnowledge = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator', 'project_manager'].includes(currentUser.value.role))
const roleLabel = computed(() => ({
  admin: '系统管理员',
  energy_admin: '能耗管理员',
  project_manager: '项目经理',
  operator: '操作员',
  viewer: '只读用户'
}[currentUser.value?.role] || '当前用户'))
const roleGuidance = computed(() => isProjectManager.value
  ? '聚焦本小区现场待办、线路设备和主备切换；账单更改、回款明细和最终关闭仍由能耗管理员负责。'
  : '先核对账单与回款，再解释费用变化，把真正需要现场确认的事项交给项目经理。')
const noCommunityAdvice = computed(() => isProjectManager.value
  ? '当前账号没有可用试点小区，请联系管理员核对项目经理的小区授权。'
  : '当前账号没有可用小区，请联系系统管理员确认小区台账和访问权限。')
const noFactsAdvice = computed(() => canManageBills.value
  ? '请先进入“统一导入”，补齐本月和对比月供电账单后再核对。'
  : '请把小区和月份反馈给能耗管理员补齐事实，不要绕过数据资格门。')

const selectedCommunity = computed(() => communities.value.find(item => item.id === communityId.value))
const focusRow = computed(() => (overview.value.communities || []).find(item => item.community_id === communityId.value) || overview.value.communities?.[0] || null)
const recoveryTotals = computed(() => recovery.value.totals || {})
const settlementCount = computed(() => recovery.value.settlement_meters?.length || 0)
const anomalySummary = computed(() => anomaly.value || {})
const monthLabel = computed(() => recordMonth.value ? `${recordMonth.value.slice(0, 7)} 月度` : '最新有数据月份')
const monthCode = computed(() => recordMonth.value ? recordMonth.value.slice(0, 7).replace('-', ' · ') : '-- · --')

const costEffectText = computed(() => {
  const totals = costVariance.value.totals
  if (!totals) return '费用拆解尚未生成或缺少对比月事实'
  return `电量影响 ${money(totals.consumption_effect)} 元，单价影响 ${money(totals.effective_rate_effect)} 元，期间影响 ${money(totals.billing_period_effect)} 元，待解释 ${money(totals.unexplained_cost_change)} 元`
})

const workflowSteps = computed(() => {
  const row = focusRow.value
  const noScope = !row
  const currentMissing = Number(row?.missing_meter_count || 0)
  const previousMissing = Number(row?.previous_missing_meter_count || 0)
  const dataReady = Boolean(row?.active_meters) && currentMissing === 0 && previousMissing === 0
  const gap = Number(recoveryTotals.value.unexplained_gap_kwh || 0)
  const outstanding = Number(row?.outstanding_amount || 0)
  const openTodos = Number(row?.open_todos || 0)
  const candidates = Number(anomalySummary.value.total || 0)
  const nonDecomposable = Number(costVariance.value.totals?.non_decomposable_line_count || 0)
  const activeCandidates = Object.entries(anomalySummary.value.by_status || {})
    .filter(([status]) => !['closed', 'dismissed'].includes(status))
    .reduce((total, [, count]) => total + Number(count || 0), 0)
  const unmapped = Number(row?.unmapped_active_meter_count || 0)

  const billStep = noScope
    ? { status: 'blocked', stateLabel: '未选择范围', detail: '请选择一个小区和月份后开始核对。' }
    : !row.active_meters
      ? { status: 'blocked', stateLabel: '没有供电表', detail: '需要先建立小区的供电边界表或独立结算表。' }
      : currentMissing
        ? { status: 'blocked', stateLabel: `缺 ${currentMissing} 块本月账单`, detail: `本月覆盖 ${row.meters_with_facts}/${row.active_meters} 块供电表，不能直接进入费用判断。` }
        : previousMissing
          ? { status: 'attention', stateLabel: `对比月缺 ${previousMissing} 块`, detail: '本月账单齐全，但对比月不完整，费用环比暂不成立。' }
          : { status: 'complete', stateLabel: '本月及基期齐全', detail: `${row.active_meters} 块应计供电表均有本月和对比月事实。` }

  let recoveryStep
  if (detailErrors.value.recovery) {
    recoveryStep = { status: 'blocked', stateLabel: '对账数据不可用', detail: '回款对账接口未能返回，请先检查服务或数据范围。' }
  } else if (!settlementCount.value) {
    recoveryStep = { status: 'attention', stateLabel: '请确认是否适用', detail: '尚未登记代收结算用户；如本小区没有代收业务，可在月结时注明不适用。' }
  } else if (outstanding || Math.abs(gap) > 0.01) {
    recoveryStep = { status: 'attention', stateLabel: '存在待核对项', detail: `未回款 ${money(outstanding)} 元；总表与用户分表待解释差额 ${number(gap)} kWh。` }
  } else {
    recoveryStep = { status: 'complete', stateLabel: '对账无待收', detail: '结算总表、用户分表、应收与实收已具备，当前未发现未回款。' }
  }

  const varianceStep = !dataReady
    ? { status: 'blocked', stateLabel: '等待账单补齐', detail: '费用拆解需要本月与对比月事实完整。' }
    : detailErrors.value.cost || !costVariance.value.lines?.length
      ? { status: 'attention', stateLabel: '尚无线路拆解', detail: '请先补线路映射，或检查本月是否已有可分析的线路事实。' }
      : nonDecomposable
        ? { status: 'attention', stateLabel: `${nonDecomposable} 条线路金额待解释`, detail: `${costEffectText.value}；先补账单或零电量原因，再结合设备、季节和现场记录解释。` }
        : { status: 'ready', stateLabel: '拆解已生成并对平', detail: `${costEffectText.value}；仍需结合设备、季节和现场记录解释。` }

  const candidateStep = detailErrors.value.anomaly
    ? { status: 'blocked', stateLabel: '候选状态不可用', detail: '候选汇总接口未能返回，不能据此判断本月是否没有待办。' }
    : !dataReady
    ? { status: 'blocked', stateLabel: '先通过数据资格门', detail: '数据不完整时不应生成或解释月度候选。' }
    : activeCandidates
      ? { status: 'attention', stateLabel: `${activeCandidates} 条待处理 / ${candidates} 条本月记录`, detail: `候选按状态管理，已排除或已关闭记录不再计作待处理；${anomalySummary.value.boundary || '不能直接定性为浪费、漏电或偷接' }。` }
      : candidates
        ? { status: 'ready', stateLabel: `${candidates} 条本月记录已收口`, detail: `当前没有未收口候选；${anomalySummary.value.boundary || '不能直接定性为浪费、漏电或偷接' }。` }
        : { status: 'ready', stateLabel: '可检查候选', detail: '当前没有已保存候选；可进入排查闭环运行本月扫描或确认无需新增。' }

  const fieldStep = openTodos
    ? { status: 'attention', stateLabel: `${openTodos} 项现场待办`, detail: isProjectManager.value ? '请补现场记录、证据编号和设备/切换信息。' : '请确认责任人和期限，并跟踪项目经理的现场证据。' }
    : { status: 'ready', stateLabel: '暂无未关闭待办', detail: '如现场知识仍不完整，可继续补充线路设备和主备切换记录。' }

  const closingIssues = currentMissing + previousMissing + openTodos + (outstanding > 0 ? 1 : 0) + (Math.abs(gap) > 0.01 ? 1 : 0) + unmapped
  const closeStep = closingIssues
    ? { status: 'attention', stateLabel: `${closingIssues} 类事项未收口`, detail: '月结前仍需处理数据缺口、未回款、线路映射或未关闭现场待办。' }
    : { status: 'ready', stateLabel: '可开始月结复核', detail: '基础事实没有明确阻断；由能耗管理员复核解释、证据和结转事项。' }

  const importTarget = canManageBills.value ? '/imports' : '/pilot-analysis'
  const recoveryTarget = canManageBills.value ? '/recovery-ledger' : '/pilot-analysis'
  return [
    { number: '01', title: '准备供电账单', ...billStep, action: canManageBills.value ? '进入统一导入' : '查看账单覆盖', to: importTarget },
    { number: '02', title: '核对用户台账', ...recoveryStep, action: canManageBills.value ? '查看抄表与回款' : '查看汇总口径', to: recoveryTarget },
    { number: '03', title: '解释费用变化', ...varianceStep, action: '查看费用拆解', to: '/pilot-analysis' },
    { number: '04', title: '形成排查候选', ...candidateStep, action: '进入候选清单', to: '/anomaly-events' },
    { number: '05', title: '协同现场排查', ...fieldStep, action: isProjectManager.value ? '处理我的待办' : '查看排查进度', to: '/anomaly-events' },
    { number: '06', title: '复核并准备月结', ...closeStep, action: openTodos ? '先处理未完成项' : '查看月结报表', to: openTodos ? '/anomaly-events' : (isProjectManager.value ? '/pilot-analysis' : '/report') }
  ]
})

const actionItems = computed(() => {
  const row = focusRow.value
  if (!row) return [{
    mark: '!',
    title: communityId.value ? '当前范围暂无月度事实' : '选择小区和月份',
    detail: communityId.value ? noFactsAdvice.value : '工作台需要明确工作范围。',
    to: communityId.value ? (canManageBills.value ? '/imports' : '/pilot-analysis') : null
  }]
  const items = []
  if (row.missing_meter_count) items.push({ mark: '账', title: `补 ${row.missing_meter_count} 块本月供电账单`, detail: '账单不全时不进入费用判断。', to: canManageBills.value ? '/imports' : '/pilot-analysis' })
  if (row.previous_missing_meter_count) items.push({ mark: '基', title: `补 ${row.previous_missing_meter_count} 块对比月事实`, detail: '补齐后才能计算可信环比。', to: canManageBills.value ? '/imports' : '/pilot-analysis' })
  if (row.unmapped_active_meter_count) items.push({ mark: '线', title: `${row.unmapped_active_meter_count} 块供电表尚未映射线路`, detail: '成本已计入，但线路归属和设备解释仍待补全。', to: canEditFieldKnowledge.value ? '/field-knowledge' : '/pilot-analysis' })
  const nonDecomposable = Number(costVariance.value.totals?.non_decomposable_line_count || 0)
  if (nonDecomposable) items.push({ mark: '费', title: `${nonDecomposable} 条线路费用变化待解释`, detail: `待解释金额 ¥ ${money(costVariance.value.totals?.unexplained_cost_change)}，先核对缺数或零电量原因。`, to: '/pilot-analysis' })
  if (row.outstanding_amount) items.push({ mark: '收', title: `未回款 ¥ ${money(row.outstanding_amount)}`, detail: '核对应收、到账和冲销记录。', to: canManageBills.value ? '/recovery-ledger' : '/pilot-analysis' })
  const gap = Number(recoveryTotals.value.unexplained_gap_kwh || 0)
  if (Math.abs(gap) > 0.01) items.push({ mark: '差', title: `待解释电量差额 ${number(gap)} kWh`, detail: '先核对期间、倍率、换表和未登记分表，不直接定性。', to: canManageBills.value ? '/recovery-ledger' : '/pilot-analysis' })
  if (row.open_todos) items.push({ mark: '查', title: `${row.open_todos} 项现场待办`, detail: '补责任人、期限、现场记录和证据编号。', to: '/anomaly-events' })
  return items.slice(0, 5)
})

const overallState = computed(() => {
  const statuses = workflowSteps.value.map(item => item.status)
  if (statuses.includes('blocked')) return { label: '存在数据阻断', className: 'blocked' }
  if (statuses.includes('attention')) return { label: '存在待处理事项', className: 'attention' }
  return { label: '可继续月度复核', className: 'ready' }
})

const quickActions = computed(() => isProjectManager.value
  ? [
      { label: '我的现场待办', to: '/anomaly-events' },
      { label: '维护线路设备', to: '/field-knowledge' },
      { label: '查看费用变化', to: '/pilot-analysis' }
    ]
  : [
      { label: '导入本月数据', to: '/imports' },
      { label: '解释费用变化', to: '/pilot-analysis' },
      { label: '维护用户回款', to: '/recovery-ledger' },
      { label: '处理排查候选', to: '/anomaly-events' }
    ])

const load = async () => {
  if (!communityId.value) {
    pageMessage.value = noCommunityAdvice.value
    return
  }
  loading.value = true
  pageMessage.value = ''
  detailErrors.value = {}
  try {
    const result = await operationsDashboardApi.get({
      community_id: communityId.value,
      record_month: recordMonth.value || undefined
    })
    if (!result.success) {
      overview.value = {}
      pageMessage.value = `${result.message || '当前范围暂无月度事实'}。${noFactsAdvice.value}`
      return
    }
    overview.value = result.data || {}
    if (!recordMonth.value && result.data?.record_month) recordMonth.value = result.data.record_month
    if (!(result.data?.communities || []).length) {
      costVariance.value = {}
      recovery.value = {}
      anomaly.value = {}
      const scope = recordMonth.value ? recordMonth.value.slice(0, 7) : '当前范围'
      pageMessage.value = `${scope} 暂无可用月度事实。${noFactsAdvice.value}`
      return
    }

    const params = { community_id: communityId.value, record_month: recordMonth.value || undefined }
    const [costResult, recoveryResult, anomalyResult] = await Promise.allSettled([
      pilotAnalysisApi.costVariance(params),
      recoveryLedgerApi.overview(params),
      anomalyEventApi.summary(params)
    ])
    if (costResult.status === 'fulfilled' && costResult.value.success) costVariance.value = costResult.value.data || {}
    else { costVariance.value = {}; detailErrors.value.cost = true }
    if (recoveryResult.status === 'fulfilled' && recoveryResult.value.success) recovery.value = recoveryResult.value.data || {}
    else { recovery.value = {}; detailErrors.value.recovery = true }
    if (anomalyResult.status === 'fulfilled' && anomalyResult.value.success) anomaly.value = anomalyResult.value.data || {}
    else { anomaly.value = {}; detailErrors.value.anomaly = true }
  } catch (error) {
    const reason = error.response?.data?.message || error.message || '本月工作台加载失败'
    pageMessage.value = `${reason}。请先重试；如持续失败，请联系管理员并提供小区、月份和发生时间。`
    ElMessage.error(pageMessage.value)
  } finally {
    loading.value = false
  }
}

const go = (path) => {
  if (!path) return
  router.push({
    path,
    query: {
      community_id: communityId.value || undefined,
      record_month: recordMonth.value || undefined
    }
  })
}

const money = (value) => Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const number = (value) => Number(value || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const rate = (value) => value === null || value === undefined ? '暂无可靠数据' : `${Number(value).toFixed(2)}%`

onMounted(async () => {
  communitiesLoading.value = true
  try {
    const result = await communityApi.list({ page_size: 200 })
    if (result.success === false) throw new Error(result.message || '小区列表加载失败')
    communities.value = result.data || []
    const requestedCommunity = Number(route.query.community_id)
    communityId.value = communities.value.some(item => item.id === requestedCommunity)
      ? requestedCommunity
      : communities.value[0]?.id || null
    recordMonth.value = typeof route.query.record_month === 'string' ? route.query.record_month : ''
    if (!communityId.value) {
      pageMessage.value = noCommunityAdvice.value
      return
    }
    await load()
  } catch (error) {
    const reason = error.response?.data?.message || error.message || '小区列表加载失败'
    pageMessage.value = `${reason}。${noCommunityAdvice.value}`
    ElMessage.error(pageMessage.value)
  } finally {
    communitiesLoading.value = false
  }
})
</script>

<style scoped>
.month-desk {
  --ink: #132b35;
  --teal: #146b70;
  --teal-bright: #22a1a4;
  --amber: #d88a1d;
  --red: #b44334;
  --paper: #f6f3ec;
  color: var(--ink);
  font-family: "Microsoft YaHei UI", "PingFang SC", sans-serif;
}
.desk-hero {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 230px;
  gap: 32px;
  min-height: 230px;
  padding: 34px 38px;
  overflow: hidden;
  color: #f7fbfa;
  background:
    linear-gradient(100deg, rgba(9, 31, 40, .98), rgba(17, 67, 74, .96) 70%, rgba(22, 105, 104, .9)),
    repeating-linear-gradient(90deg, transparent 0 39px, rgba(255,255,255,.05) 40px);
  border-left: 7px solid var(--amber);
}
.desk-hero::after { content: ""; position: absolute; right: 180px; bottom: -90px; width: 340px; height: 220px; border: 1px solid rgba(255,255,255,.13); transform: rotate(-18deg); }
.hero-copy { position: relative; z-index: 1; align-self: center; }
.eyebrow { color: #f1b75f; font: 700 11px/1.2 Bahnschrift, sans-serif; letter-spacing: .2em; }
.hero-copy h1 { margin: 10px 0 9px; font: 700 36px/1.15 "Microsoft YaHei UI", sans-serif; letter-spacing: .04em; }
.hero-copy p { max-width: 820px; color: #c8d7d9; font-size: 14px; line-height: 1.8; }
.scope-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }
.scope-pills span { padding: 6px 10px; color: #d8e7e7; background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.12); font-size: 12px; }
.cycle-stamp { position: relative; z-index: 1; display: flex; align-self: stretch; flex-direction: column; justify-content: center; padding: 22px; background: rgba(5, 23, 29, .28); border: 1px solid rgba(255,255,255,.16); }
.cycle-stamp small { color: #89b7ba; font: 700 10px Bahnschrift, sans-serif; letter-spacing: .18em; }
.cycle-stamp strong { margin: 12px 0; color: #fff; font: 700 29px Bahnschrift, Consolas, monospace; letter-spacing: .05em; }
.cycle-stamp span { color: #f0be73; font-size: 12px; line-height: 1.5; }
.scope-bar { display: grid; grid-template-columns: minmax(190px, 1fr) 230px 190px auto auto; gap: 12px; align-items: center; padding: 14px 18px; background: #fff; border-bottom: 1px solid #dbe4e5; box-shadow: 0 3px 12px rgba(17, 45, 55, .07); }
.scope-heading span, .section-title > div > span { display: block; color: #71858c; font: 700 10px Bahnschrift, sans-serif; letter-spacing: .14em; text-transform: uppercase; }
.scope-heading strong { display: block; margin-top: 4px; font-size: 14px; }
.scope-control { width: 100%; }
.scope-state { display: flex; align-items: center; gap: 8px; min-width: 130px; color: #49616a; font-size: 12px; font-weight: 700; }
.scope-state i { width: 9px; height: 9px; background: #1b8a72; border-radius: 50%; box-shadow: 0 0 0 4px rgba(27,138,114,.12); }
.scope-state.attention i { background: var(--amber); box-shadow: 0 0 0 4px rgba(216,138,29,.13); }
.scope-state.blocked i { background: var(--red); box-shadow: 0 0 0 4px rgba(180,67,52,.12); }
.page-alert { margin-top: 14px; }
.workflow-panel { margin-top: 14px; padding: 24px; background: var(--paper); border: 1px solid #e1ddd2; }
.section-title { display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; margin-bottom: 20px; }
.section-title h2 { margin: 6px 0 0; font-size: 21px; letter-spacing: .01em; }
.section-title.compact { margin-bottom: 14px; }
.section-title.compact h2 { font-size: 18px; }
.legend { display: flex; flex-wrap: wrap; gap: 13px; color: #63767d; font-size: 11px; }
.legend span::before { content: ""; display: inline-block; width: 7px; height: 7px; margin-right: 6px; border-radius: 50%; background: #81949a; }
.legend .complete::before { background: #1b8a72; }.legend .ready::before { background: var(--teal-bright); }.legend .attention::before { background: var(--amber); }.legend .blocked::before { background: var(--red); }
.workflow-rail { display: grid; grid-template-columns: repeat(6, minmax(150px, 1fr)); gap: 1px; background: #cfd8d8; border: 1px solid #cfd8d8; }
.workflow-step { position: relative; min-height: 270px; padding: 18px 16px 16px; background: #fff; animation: rail-in .38s both; animation-delay: var(--delay); }
.workflow-step::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 4px; background: #81949a; }
.workflow-step.complete::before { background: #1b8a72; }.workflow-step.ready::before { background: var(--teal-bright); }.workflow-step.attention::before { background: var(--amber); }.workflow-step.blocked::before { background: var(--red); }
.step-index { color: #a2b0b4; font: 700 25px Bahnschrift, Consolas, monospace; }
.step-heading { margin-top: 18px; }
.step-heading h3 { min-height: 43px; margin: 0; font-size: 15px; line-height: 1.45; }
.state-chip { display: inline-block; margin-top: 8px; padding: 4px 7px; color: #526970; background: #edf2f2; font-size: 10px; font-weight: 700; }
.complete .state-chip { color: #176b58; background: #e6f4ee; }.ready .state-chip { color: #11666d; background: #e1f2f3; }.attention .state-chip { color: #98590a; background: #fff0d8; }.blocked .state-chip { color: #9c372d; background: #fbe8e5; }
.step-body > p { min-height: 76px; margin: 12px 0; color: #687c83; font-size: 12px; line-height: 1.65; }
.step-action { display: flex; justify-content: space-between; align-items: center; width: 100%; padding: 9px 0 6px; color: var(--ink); background: transparent; border: 0; border-top: 1px solid #dfe6e6; cursor: pointer; font: 700 12px "Microsoft YaHei UI", sans-serif; text-align: left; }
.step-action:hover { color: var(--teal); }.step-action:disabled { color: #a5b0b4; cursor: default; }
.truth-note { display: grid; grid-template-columns: 110px 1fr; gap: 18px; margin-top: 14px; padding: 12px 15px; color: #62777e; background: rgba(255,255,255,.62); border-left: 3px solid #71858c; font-size: 12px; line-height: 1.65; }
.truth-note strong { color: var(--ink); }
.desk-grid { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(330px, .85fr); gap: 14px; margin-top: 14px; }
.facts-panel { padding: 22px; background: #fff; border: 1px solid #dfe6e7; }
.fact-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.fact { min-height: 126px; padding: 16px; background: #f6f9f9; border-top: 3px solid #6f8990; }
.fact.cost,.fact.recovery { border-color: var(--teal); }.fact.outstanding,.fact.delta { border-color: var(--amber); }.fact.burden { border-color: var(--red); }.fact.candidate { border-color: #3f6574; }
.fact span,.fact small { display: block; color: #6b7d84; font-size: 11px; }.fact strong { display: block; margin: 10px 0 7px; font: 700 20px Bahnschrift, Consolas, monospace; }
.attention-panel { padding: 22px; color: #eef6f5; background: #152f39; border-top: 5px solid var(--amber); }
.section-title.inverse span { color: #8eafb2; }.section-title.inverse h2 { color: #fff; }
.action-list { display: grid; gap: 7px; }
.action-list button { display: grid; grid-template-columns: 34px 1fr 16px; gap: 11px; align-items: center; width: 100%; padding: 11px 8px; color: #eef6f5; background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.08); cursor: pointer; text-align: left; transition: .18s ease; }
.action-list button:hover { background: rgba(255,255,255,.09); transform: translateX(3px); }
.action-mark { display: grid; place-items: center; width: 30px; height: 30px; color: #17303a; background: #e6aa4d; font-weight: 800; }
.action-list strong,.action-list small { display: block; }.action-list strong { font-size: 12px; }.action-list small { margin-top: 3px; color: #a9c0c3; font-size: 10px; line-height: 1.45; }.action-list b { color: #e8b563; }
.all-clear { padding: 28px 5px; }.all-clear strong { color: #6bc0b1; font: 700 13px Bahnschrift, sans-serif; letter-spacing: .12em; }.all-clear p { margin-top: 10px; color: #b6c8ca; font-size: 12px; line-height: 1.7; }
.quick-strip { display: flex; align-items: center; gap: 10px; margin-top: 14px; padding: 14px 18px; background: #fff; border-left: 4px solid var(--teal); }
.quick-strip > div { margin-right: auto; }.quick-strip span,.quick-strip strong { display: block; }.quick-strip span { color: #71858c; font-size: 10px; letter-spacing: .12em; }.quick-strip strong { margin-top: 3px; font-size: 13px; }
@keyframes rail-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@media (max-width: 1320px) { .workflow-rail { grid-template-columns: repeat(3, 1fr); }.workflow-step { min-height: 235px; }.desk-grid { grid-template-columns: 1fr; } }
@media (max-width: 980px) { .scope-bar { grid-template-columns: 1fr 1fr; }.scope-heading,.scope-state { grid-column: 1 / -1; }.fact-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 700px) {
  .desk-hero { grid-template-columns: 1fr; min-height: auto; padding: 25px 20px; }.hero-copy h1 { font-size: 28px; }.cycle-stamp { min-height: 118px; }.desk-hero::after { display: none; }
  .scope-bar { grid-template-columns: 1fr; }.scope-heading,.scope-state { grid-column: auto; }.scope-bar :deep(.el-button),.scope-control { width: 100%; }
  .workflow-panel,.facts-panel,.attention-panel { padding: 17px; }.section-title { align-items: flex-start; flex-direction: column; gap: 10px; }.workflow-rail { grid-template-columns: 1fr; }.workflow-step { min-height: auto; }.step-heading h3,.step-body > p { min-height: auto; }
  .truth-note { grid-template-columns: 1fr; gap: 4px; }.fact-grid { grid-template-columns: 1fr; }.quick-strip { align-items: stretch; flex-direction: column; }.quick-strip > div { margin: 0 0 5px; }.quick-strip :deep(.el-button) { width: 100%; margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) { .workflow-step { animation: none; }.action-list button { transition: none; } }
</style>
