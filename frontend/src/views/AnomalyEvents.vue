<template>
  <div class="event-console">
    <section class="console-header">
      <div>
        <div class="eyebrow">MONTHLY ENERGY CONTROL</div>
        <h1>{{ isProjectManager ? '我的现场待办' : '异常排查闭环' }}</h1>
        <p>从月度候选到现场证据、整改和复核。系统不把统计异常直接定性为偷接、漏电或浪费。</p>
      </div>
      <div class="rule-badge">
        <span>规则版本</span>
        <strong>{{ scanMeta.rule_version || '等待扫描' }}</strong>
      </div>
    </section>

    <el-card shadow="never" class="control-panel">
      <el-form :inline="true" :model="filters">
        <el-form-item label="小区">
          <el-select v-model="filters.community_id" clearable filterable placeholder="全部小区" style="width: 190px">
            <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="月份">
          <el-date-picker v-model="filters.record_month" type="month" value-format="YYYY-MM-01" placeholder="最新有数据月份" />
        </el-form-item>
        <el-form-item label="状态">
          <el-button-group v-if="isProjectManager">
            <el-button :type="filters.status === 'open' ? 'primary' : ''" @click="setQueueStatus('open')">待处理</el-button>
            <el-button :type="filters.status === '' ? 'primary' : ''" @click="setQueueStatus('')">全部</el-button>
          </el-button-group>
          <el-select v-else v-model="filters.status" clearable placeholder="全部状态" style="width: 170px">
            <el-option label="待处理（未关闭/未排除）" value="open" />
            <el-option v-for="(label, value) in statusLabels" :key="value" :label="label" :value="value" />
          </el-select>
        </el-form-item>
        <el-form-item label="等级">
          <el-select v-model="filters.severity" clearable placeholder="全部等级" style="width: 130px">
            <el-option label="紧急" value="urgent" />
            <el-option label="高" value="high" />
            <el-option label="一般" value="normal" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadEvents" :loading="loading">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
          <el-button v-if="canManageFacts" type="warning" plain @click="scanMonth" :loading="scanning">生成本月候选</el-button>
        </el-form-item>
      </el-form>
      <div class="boundary-note">
        <strong v-if="isProjectManager">当前默认：仅显示未关闭、未排除的现场待办；可切换“全部”查看历史记录。 </strong>
        {{ summary.boundary || '异常事件为排查候选，必须结合账单、设备记录和现场证据。' }}
      </div>
    </el-card>

    <el-row :gutter="14" class="summary-grid">
      <el-col :span="6"><div class="metric"><span>候选总数</span><strong>{{ summary.total || 0 }}</strong></div></el-col>
      <el-col :span="6"><div class="metric amber"><span>待处理</span><strong>{{ openCount }}</strong></div></el-col>
      <el-col :span="6"><div class="metric red"><span>高/紧急</span><strong>{{ highCount }}</strong></div></el-col>
      <el-col :span="6"><div class="metric slate"><span>质量不合格</span><strong>{{ summary.ineligible || 0 }}</strong></div></el-col>
    </el-row>

    <el-card shadow="never" class="event-table-card">
      <template #header>
        <div class="table-title">
          <div><strong>{{ isProjectManager ? '我的现场队列' : '排查队列' }}</strong><span>按月份和严重度核查，不按“异常率”追责</span></div>
          <span class="count">{{ pagination.total }} ITEMS</span>
        </div>
      </template>
      <el-table :data="events" v-loading="loading" stripe border>
        <el-table-column prop="record_month" label="月份" width="105" />
        <el-table-column prop="community_name" label="小区" min-width="120" />
        <el-table-column label="供电来源" min-width="165">
          <template #default="{ row }">
            <strong>{{ sourceTitle(row) }}</strong>
            <span class="muted source-kind">{{ row.source_type === 'supply_group' ? '主备组合' : '物理电表' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="线路/设备" min-width="130">
          <template #default="{ row }">{{ row.logical_line?.name || row.meter_type || '-' }}</template>
        </el-table-column>
        <el-table-column label="候选类型" min-width="150">
          <template #default="{ row }">{{ typeLabels[row.anomaly_type] || row.anomaly_type }}</template>
        </el-table-column>
        <el-table-column label="本月 / 基准" width="145" align="right">
          <template #default="{ row }">
            <span class="number">{{ formatNumber(row.evidence.current_consumption_kwh) }}</span>
            <span class="muted"> / {{ formatNumber(baselineValue(row)) }} kWh</span>
          </template>
        </el-table-column>
        <el-table-column label="等级" width="85" align="center">
          <template #default="{ row }"><el-tag :type="severityType(row.severity)">{{ severityLabel(row.severity) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="状态" width="105">
          <template #default="{ row }"><span class="status-dot" :class="row.status"></span>{{ statusLabels[row.status] || row.status }}</template>
        </el-table-column>
        <el-table-column prop="assigned_to" label="责任人" width="100"><template #default="{ row }">{{ row.assigned_to || '未指派' }}</template></el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }"><el-button link type="primary" @click="openEvent(row.id)">查看推进</el-button></template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.page_size"
        :total="pagination.total"
        layout="total, prev, pager, next"
        style="margin-top: 16px; justify-content: flex-end"
        @current-change="loadEvents"
      />
    </el-card>

    <el-drawer v-model="drawerVisible" size="760px" :title="detail ? `${sourceTitle(detail)} · ${typeLabels[detail.anomaly_type] || detail.anomaly_type}` : '事件详情'">
      <template v-if="detail">
        <el-alert
          title="以下原因均为待核实假设；只有现场证据可以确认原因。"
          type="warning"
          :closable="false"
          style="margin-bottom: 16px"
        />
        <div class="detail-meta">
          <div><span>小区</span><strong>{{ detail.community_name }}</strong></div>
          <div><span>月份</span><strong>{{ detail.record_month }}</strong></div>
          <div><span>位置</span><strong>{{ detail.location || '-' }}</strong></div>
          <div><span>数据资格</span><strong>{{ eligibilityLabel(detail.eligibility_status) }}</strong></div>
          <div><span>供电来源</span><strong>{{ detail.source_type === 'supply_group' ? '主备供电组合' : '物理电表' }}</strong></div>
          <div><span>回路 / 设备</span><strong>{{ detail.logical_line?.name || detail.circuit_name || '-' }} / {{ detail.equipment_name || '-' }}</strong></div>
          <div><span>上级电表</span><strong>{{ detail.parent_meter_no || '无' }}</strong></div>
        </div>

        <template v-if="detail.source_type === 'supply_group'">
          <h3>供电组合证据</h3>
          <el-alert
            :title="detail.evidence.switch_context?.interpretation"
            :type="detail.evidence.switch_context?.status === 'dual_positive_without_recorded_switch' ? 'warning' : 'info'"
            :closable="false"
            style="margin-bottom: 12px"
          />
          <el-descriptions :column="2" border size="small" class="group-summary">
            <el-descriptions-item label="供电组合">{{ detail.evidence.supply_group_code }} · {{ detail.evidence.supply_group_name }}</el-descriptions-item>
            <el-descriptions-item label="逻辑线路">{{ detail.evidence.logical_line?.code }} · {{ detail.evidence.logical_line?.name }}</el-descriptions-item>
            <el-descriptions-item label="组合电量">{{ formatNumber(detail.evidence.current_consumption_kwh) }} kWh</el-descriptions-item>
            <el-descriptions-item label="组合电费">{{ formatNumber(detail.evidence.current_cost) }} 元</el-descriptions-item>
            <el-descriptions-item label="互斥假设">{{ detail.evidence.switch_context?.mutual_exclusion_assumption ? '是' : '否/待确认' }}</el-descriptions-item>
            <el-descriptions-item label="本月切换记录">{{ detail.evidence.switch_context?.recorded_switch_count || 0 }} 条</el-descriptions-item>
          </el-descriptions>
          <h4>物理表明细</h4>
          <el-table :data="detail.evidence.member_records || []" border size="small">
            <el-table-column label="角色" width="75"><template #default="{ row }">{{ supplyRoleLabel(row.supply_role) }}</template></el-table-column>
            <el-table-column prop="meter_no" label="电表编号" min-width="125" />
            <el-table-column label="电量(kWh)" width="110" align="right"><template #default="{ row }">{{ formatNumber(row.consumption_kwh) }}</template></el-table-column>
            <el-table-column label="电费(元)" width="100" align="right"><template #default="{ row }">{{ formatNumber(row.electricity_cost) }}</template></el-table-column>
            <el-table-column label="计费期间" min-width="180"><template #default="{ row }">{{ row.billing_period_start || '-' }} 至 {{ row.billing_period_end || '-' }}</template></el-table-column>
            <el-table-column label="事实版本" width="85"><template #default="{ row }">v{{ row.revision_no || 0 }}</template></el-table-column>
          </el-table>
          <div v-if="detail.evidence.equipment?.length" class="equipment-list">
            <span>关联设备</span>
            <el-tag v-for="item in detail.evidence.equipment" :key="item.id" type="info" effect="plain">
              {{ item.name }} × {{ formatNumber(item.quantity) }}{{ item.unit }}
            </el-tag>
          </div>
          <div v-if="detail.evidence.switch_events?.length" class="switch-list">
            <strong>本月登记切换</strong>
            <div v-for="item in detail.evidence.switch_events" :key="item.id">
              {{ item.switched_at }} · {{ item.from_meter_no || '-' }} → {{ item.to_meter_no || '-' }} · {{ item.reason }} · 证据 {{ item.evidence_reference || '待补' }}
            </div>
          </div>
        </template>

        <h3>触发证据</h3>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item v-for="(value, key) in visibleEvidence" :key="key" :label="evidenceLabels[key] || key">
            {{ displayValue(value) }}
          </el-descriptions-item>
        </el-descriptions>
        <div v-if="canCorrectFact" class="correction-entry">
          <div>
            <strong>源数据版本 v{{ detail.fact?.revision_no || 0 }}</strong>
            <span>如账单、示数或倍率核对后确认数据有误，可更正；原值和新值都会保留。</span>
          </div>
          <el-button type="warning" plain @click="openCorrection">更正源数据</el-button>
        </div>

        <template v-if="detail.fact_revisions?.length">
          <h3>供电事实修订历史</h3>
          <el-table :data="detail.fact_revisions" border size="small">
            <el-table-column prop="revision_no" label="版本" width="70"><template #default="{ row }">v{{ row.revision_no }}</template></el-table-column>
            <el-table-column prop="created_at" label="时间" width="165" />
            <el-table-column prop="actor" label="更正人" width="100" />
            <el-table-column prop="reason" label="原因" min-width="150" />
            <el-table-column prop="evidence_reference" label="证据编号" min-width="155" />
            <el-table-column label="变更" min-width="220"><template #default="{ row }">{{ revisionSummary(row) }}</template></el-table-column>
          </el-table>
        </template>

        <template v-if="detail.evidence_reference || detail.verification_result">
          <h3>现场与复核记录</h3>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="证据位置 / 编号">{{ detail.evidence_reference || '-' }}</el-descriptions-item>
            <el-descriptions-item label="复核月份">{{ detail.verified_month || '-' }}</el-descriptions-item>
            <el-descriptions-item label="验证方法">{{ detail.verification_method || '-' }}</el-descriptions-item>
            <el-descriptions-item label="复核结论">{{ detail.verification_result || '-' }}</el-descriptions-item>
            <el-descriptions-item label="经复核减少量">
              {{ formatNumber(detail.verified_reduction_kwh) }} kWh / {{ formatNumber(detail.verified_reduction_amount) }} 元
            </el-descriptions-item>
          </el-descriptions>
        </template>

        <h3>待核实假设</h3>
        <div class="hypothesis" v-for="item in detail.hypotheses" :key="item.label">
          <span>{{ item.label }}</span><el-tag size="small" type="info">{{ item.status }}</el-tag>
        </div>

        <h3>现场检查清单</h3>
        <el-checkbox v-for="item in detail.suggested_checks" :key="item" :model-value="false" class="check-item">{{ item }}</el-checkbox>

        <template v-if="nextStatuses.length">
          <h3>推进事件</h3>
          <el-form :model="transitionForm" label-width="100px" class="transition-form">
            <el-form-item label="下一状态"><el-select v-model="transitionForm.status" style="width: 100%"><el-option v-for="status in nextStatuses" :key="status" :label="statusLabels[status]" :value="status" /></el-select></el-form-item>
            <el-form-item label="操作人"><el-input v-model="transitionForm.actor" placeholder="必填" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'assigned'" label="责任人"><el-input v-model="transitionForm.assigned_to" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'assigned'" label="完成期限"><el-date-picker v-model="transitionForm.due_date" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'investigating'" label="检查记录"><el-input v-model="transitionForm.inspection_notes" type="textarea" :rows="3" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'remediated'" label="整改措施"><el-input v-model="transitionForm.action_taken" type="textarea" :rows="3" /></el-form-item>
            <el-form-item v-if="['investigating', 'remediated', 'verified', 'dismissed'].includes(transitionForm.status)" label="证据位置"><el-input v-model="transitionForm.evidence_reference" placeholder="共享盘相对路径、档案编号或纸质记录编号；不要粘贴敏感原文" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'verified'" label="复核结果"><el-input v-model="transitionForm.verification_result" type="textarea" :rows="3" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'verified'" label="复核月份"><el-date-picker v-model="transitionForm.verified_month" type="month" value-format="YYYY-MM-01" style="width: 100%" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'verified'" label="验证方法"><el-input v-model="transitionForm.verification_method" type="textarea" :rows="2" placeholder="例如：同表自然月对比；是否调整天气、入住率和运行时长" /></el-form-item>
            <el-form-item v-if="transitionForm.status === 'verified'" label="减少电量"><el-input-number v-model="transitionForm.verified_reduction_kwh" :min="0" :precision="2" style="width: 100%" /><span class="field-hint">kWh，可留空；这是人工复核值，不是系统自动归因。</span></el-form-item>
            <el-form-item v-if="transitionForm.status === 'verified'" label="减少电费"><el-input-number v-model="transitionForm.verified_reduction_amount" :min="0" :precision="2" style="width: 100%" /><span class="field-hint">元，可留空；请在验证方法中写明口径。</span></el-form-item>
            <el-form-item label="证据/说明"><el-input v-model="transitionForm.note" type="textarea" :rows="3" :placeholder="requiresNote ? '必填：写明证据位置或处理结论' : '可选'" /></el-form-item>
            <el-form-item><el-button type="primary" @click="submitTransition" :loading="transitioning">确认推进</el-button></el-form-item>
          </el-form>
        </template>

        <h3>审计轨迹</h3>
        <el-timeline>
          <el-timeline-item v-for="item in detail.history" :key="item.id" :timestamp="item.created_at" placement="top">
            <strong>{{ statusLabels[item.to_status] || item.to_status }}</strong> · {{ item.actor }}
            <div class="muted">{{ item.note || '无补充说明' }}</div>
          </el-timeline-item>
        </el-timeline>
      </template>
    </el-drawer>

    <el-dialog v-model="correctionDialogVisible" title="更正月度用电事实" width="560px">
      <el-alert
        title="更正不会改写本异常事件的历史证据；重新扫描时将按新版本重新判断。"
        type="warning"
        :closable="false"
        style="margin-bottom: 16px"
      />
      <el-form :model="correctionForm" label-width="105px">
        <el-form-item label="用电量(kWh)"><el-input-number v-model="correctionForm.consumption" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="电费金额(元)"><el-input-number v-model="correctionForm.amount" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="上期示数"><el-input-number v-model="correctionForm.previous_reading" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="本期示数"><el-input-number v-model="correctionForm.current_reading" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="计量倍率"><el-input-number v-model="correctionForm.meter_multiplier" :min="0.0001" :precision="4" style="width: 100%" /></el-form-item>
        <el-form-item label="计费开始"><el-date-picker v-model="correctionForm.billing_period_start" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item>
        <el-form-item label="计费结束"><el-date-picker v-model="correctionForm.billing_period_end" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item>
        <el-form-item label="质量状态">
          <el-select v-model="correctionForm.quality_status" style="width: 100%">
            <el-option label="有效" value="valid" />
            <el-option label="待人工复核" value="manual_review" />
            <el-option label="无效" value="invalid" />
            <el-option label="历史未核验" value="legacy_unverified" />
          </el-select>
        </el-form-item>
        <el-form-item label="质量说明"><el-input v-model="correctionForm.quality_notes" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="更正人"><el-input v-model="correctionForm.actor" placeholder="必填；启用登录后自动以登录账号为准" /></el-form-item>
        <el-form-item label="更正原因"><el-input v-model="correctionForm.reason" type="textarea" :rows="3" placeholder="必填：写明依据，如供电账单复核、倍率修正" /></el-form-item>
        <el-form-item label="证据编号"><el-input v-model="correctionForm.evidence_reference" placeholder="必填：账单编号、照片档案号或共享盘相对位置" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="correctionDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="correcting" @click="submitCorrection">确认更正并留痕</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { anomalyEventApi, communityApi, dataRevisionApi } from '@/api'

const communities = ref([])
const events = ref([])
const summary = ref({})
const scanMeta = ref({})
const loading = ref(false)
const scanning = ref(false)
const transitioning = ref(false)
const correcting = ref(false)
const correctionDialogVisible = ref(false)
const drawerVisible = ref(false)
const detail = ref(null)
const currentUser = computed(() => {
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const isProjectManager = computed(() => currentUser.value?.role === 'project_manager')
const defaultQueueStatus = () => isProjectManager.value ? 'open' : ''
const filters = ref({ community_id: null, record_month: '', status: defaultQueueStatus(), severity: '' })
const pagination = ref({ page: 1, page_size: 50, total: 0 })

const statusLabels = { candidate: '待研判', assigned: '已指派', investigating: '排查中', remediated: '已整改', verified: '已复核', dismissed: '已排除', closed: '已关闭' }
const typeLabels = ref({})
const transitionMap = { candidate: ['assigned', 'investigating', 'dismissed'], assigned: ['investigating', 'dismissed'], investigating: ['remediated', 'dismissed'], remediated: ['verified', 'investigating'], verified: ['closed', 'investigating'], dismissed: ['closed', 'investigating'], closed: [] }
const transitionForm = ref({ status: '', actor: '', assigned_to: '', due_date: '', inspection_notes: '', action_taken: '', evidence_reference: '', verification_result: '', verified_month: '', verification_method: '', verified_reduction_kwh: null, verified_reduction_amount: null, note: '' })
const correctionForm = ref({ consumption: 0, amount: 0, previous_reading: null, current_reading: null, meter_multiplier: 1, billing_period_start: '', billing_period_end: '', quality_status: 'valid', quality_notes: '', actor: '', reason: '', evidence_reference: '' })
const evidenceLabels = { current_consumption_kwh: '本月电量(kWh)', current_cost: '本月电费(元)', parent_consumption_kwh: '上级表电量(kWh)', child_total_consumption_kwh: '下级表合计(kWh)', unexplained_gap_kwh: '未解释差额(kWh)', absolute_gap_pct: '差额比例(%)', direction: '差额方向', children: '下级表明细', previous_month: '上月', previous_consumption_kwh: '上月电量(kWh)', month_over_month_change_pct: '环比(%)', absolute_change_kwh: '增加电量(kWh)', peer_count: '同类样本数', peer_median_kwh: '同类中位数(kWh)', peer_ratio: '同类倍数', current_effective_rate: '本月有效单价', baseline_effective_rate: '历史有效单价', rate_change_pct: '单价变化(%)', quality_status: '质量状态', quality_notes: '质量说明', zero_consumption: '零用电待核实', billing_period_start: '计费开始', billing_period_end: '计费结束', previous_reading: '上期示数', current_reading: '本期示数', meter_multiplier: '计量倍率', source_batch_id: '来源批次', source_row_id: '来源行', fact_revision_no: '事实版本', rule_version: '规则版本' }
const revisionFieldLabels = { consumption: '用电量', amount: '电费', previous_reading: '上期示数', current_reading: '本期示数', meter_multiplier: '倍率', billing_period_start: '计费开始', billing_period_end: '计费结束', quality_status: '质量状态', quality_notes: '质量说明' }
const structuredEvidenceKeys = new Set(['source_type', 'supply_group_id', 'supply_group_code', 'supply_group_name', 'logical_line', 'equipment', 'member_records', 'missing_members', 'switch_events', 'switch_context'])

const canManageFacts = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))
const canAdvance = computed(() => !currentUser.value || currentUser.value.role !== 'viewer')
const canCorrectFact = computed(() => Boolean(
  canManageFacts.value && detail.value?.anomaly_type === 'data_quality' && detail.value?.source_type !== 'supply_group'
))
const visibleEvidence = computed(() => Object.fromEntries(
  Object.entries(detail.value?.evidence || {}).filter(([key]) => !structuredEvidenceKeys.has(key))
))
const nextStatuses = computed(() => {
  if (!detail.value || !canAdvance.value) return []
  const options = transitionMap[detail.value.status] || []
  return currentUser.value?.role === 'project_manager'
    ? options.filter(status => !['closed', 'dismissed'].includes(status))
    : options
})
const requiresNote = computed(() => ['dismissed', 'remediated', 'verified', 'closed'].includes(transitionForm.value.status))
const openCount = computed(() => Object.entries(summary.value.by_status || {}).filter(([key]) => !['closed', 'dismissed'].includes(key)).reduce((sum, [, value]) => sum + value, 0))
const highCount = computed(() => Number(summary.value.by_severity?.high || 0) + Number(summary.value.by_severity?.urgent || 0))

const currentActor = () => {
  try {
    const user = JSON.parse(sessionStorage.getItem('current_user'))
    return user?.username || user?.display_name || ''
  } catch { return '' }
}
const newTransitionForm = () => ({
  status: nextStatuses.value[0] || '',
  actor: currentActor(),
  assigned_to: detail.value?.assigned_to || '',
  due_date: detail.value?.due_date || '',
  inspection_notes: '',
  action_taken: '',
  evidence_reference: detail.value?.evidence_reference || '',
  verification_result: '',
  verified_month: '',
  verification_method: '',
  verified_reduction_kwh: null,
  verified_reduction_amount: null,
  note: ''
})

const queryParams = () => ({ ...filters.value, page: pagination.value.page, page_size: pagination.value.page_size })
const loadEvents = async () => {
  loading.value = true
  try {
    const [listResult, summaryResult] = await Promise.all([anomalyEventApi.list(queryParams()), anomalyEventApi.summary(filters.value)])
    events.value = listResult.data || []
    pagination.value = { ...pagination.value, ...(listResult.pagination || {}) }
    typeLabels.value = listResult.type_labels || {}
    summary.value = summaryResult.data || {}
  } finally { loading.value = false }
}
const scanMonth = async () => {
  scanning.value = true
  try {
    const result = await anomalyEventApi.scan({ community_id: filters.value.community_id, record_month: filters.value.record_month || null })
    if (result.success) {
      scanMeta.value = result.data
      filters.value.record_month = result.data.record_month
      ElMessage.success(`新增 ${result.data.created_events} 个候选，已有 ${result.data.existing_events} 个`)
      await loadEvents()
    }
  } finally { scanning.value = false }
}
const openEvent = async (id) => {
  const result = await anomalyEventApi.get(id)
  detail.value = result.data
  transitionForm.value = newTransitionForm()
  drawerVisible.value = true
}
const submitTransition = async () => {
  if (!transitionForm.value.status || !transitionForm.value.actor) { ElMessage.warning('请选择下一状态并填写操作人'); return }
  transitioning.value = true
  try {
    const result = await anomalyEventApi.transition(detail.value.id, transitionForm.value)
    if (result.success) {
      detail.value = result.data
      ElMessage.success(result.message)
      transitionForm.value = newTransitionForm()
      await loadEvents()
    }
  } finally { transitioning.value = false }
}
const openCorrection = () => {
  let currentUser = null
  try { currentUser = JSON.parse(sessionStorage.getItem('current_user')) } catch { currentUser = null }
  correctionForm.value = {
    consumption: Number(detail.value.fact?.consumption || 0),
    amount: Number(detail.value.fact?.amount || 0),
    previous_reading: detail.value.fact?.previous_reading ?? null,
    current_reading: detail.value.fact?.current_reading ?? null,
    meter_multiplier: detail.value.fact?.meter_multiplier ?? 1,
    billing_period_start: detail.value.fact?.billing_period_start || '',
    billing_period_end: detail.value.fact?.billing_period_end || '',
    quality_status: detail.value.fact?.quality_status || 'manual_review',
    quality_notes: detail.value.fact?.quality_notes || '',
    actor: currentUser?.username || currentUser?.display_name || '',
    reason: '',
    evidence_reference: ''
  }
  correctionDialogVisible.value = true
}
const submitCorrection = async () => {
  if (!correctionForm.value.actor || correctionForm.value.reason.trim().length < 4 || correctionForm.value.evidence_reference.trim().length < 4) {
    ElMessage.warning('请填写更正人、至少4个字符的更正原因和证据编号')
    return
  }
  correcting.value = true
  try {
    const result = await dataRevisionApi.correctPowerRecord(detail.value.power_record_id, {
      actor: correctionForm.value.actor,
      reason: correctionForm.value.reason,
      evidence_reference: correctionForm.value.evidence_reference,
      changes: {
        consumption: correctionForm.value.consumption,
        amount: correctionForm.value.amount,
        previous_reading: correctionForm.value.previous_reading,
        current_reading: correctionForm.value.current_reading,
        meter_multiplier: correctionForm.value.meter_multiplier,
        billing_period_start: correctionForm.value.billing_period_start || null,
        billing_period_end: correctionForm.value.billing_period_end || null,
        quality_status: correctionForm.value.quality_status,
        quality_notes: correctionForm.value.quality_notes
      }
    })
    if (!result.success) {
      ElMessage.error(result.message || '更正失败')
      return
    }
    ElMessage.success(result.message)
    correctionDialogVisible.value = false
    await openEvent(detail.value.id)
    await loadEvents()
  } finally { correcting.value = false }
}
const setQueueStatus = (status) => {
  filters.value.status = status
  pagination.value.page = 1
  loadEvents()
}
const resetFilters = () => { filters.value = { community_id: null, record_month: '', status: defaultQueueStatus(), severity: '' }; pagination.value.page = 1; loadEvents() }
const formatNumber = (value) => value === null || value === undefined ? '-' : Number(value).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const displayValue = (value) => Array.isArray(value)
  ? value.map(item => typeof item === 'object' ? JSON.stringify(item) : item).join('；')
  : (typeof value === 'object' && value !== null ? JSON.stringify(value) : (value ?? '-'))
const baselineValue = (row) => row.baseline.median_kwh ?? row.evidence.peer_median_kwh ?? row.evidence.child_total_consumption_kwh ?? row.evidence.baseline_effective_rate
const severityType = (value) => value === 'urgent' ? 'danger' : value === 'high' ? 'warning' : 'info'
const severityLabel = (value) => value === 'urgent' ? '紧急' : value === 'high' ? '高' : '一般'
const sourceTitle = (row) => row?.source_display_name || row?.meter_no || '-'
const supplyRoleLabel = (value) => ({ primary: '主供', backup: '备供' }[value] || value || '-')
const eligibilityLabel = (value) => ({ eligible: '可分析', ineligible: '仅质量核查', context_review: '可分析，需补切换背景' }[value] || value || '-')
const revisionSummary = (revision) => Object.keys(revision.after || {})
  .filter(key => Object.prototype.hasOwnProperty.call(revision.before || {}, key) && revision.before[key] !== revision.after[key] && key !== 'revision_no')
  .map(key => `${revisionFieldLabels[key] || key}: ${displayValue(revision.before[key])} → ${displayValue(revision.after[key])}`)
  .join('；') || '仅更新修订元数据'

onMounted(async () => {
  const result = await communityApi.list({ page_size: 200 })
  communities.value = result.data || []
  await loadEvents()
})
</script>

<style scoped>
.event-console { color: #152536; }
.console-header { display: flex; justify-content: space-between; align-items: flex-end; padding: 22px 26px; background: #102534; color: white; border-left: 6px solid #d97706; }
.eyebrow { color: #f3b45c; letter-spacing: .16em; font-size: 11px; font-weight: 700; }
h1 { margin: 5px 0 7px; font-size: 28px; }
.console-header p { max-width: 760px; color: #c7d3db; line-height: 1.6; }
.rule-badge { min-width: 220px; padding: 12px 15px; border: 1px solid #3d5665; background: #0b1c27; }
.rule-badge span, .rule-badge strong { display: block; }
.rule-badge span { color: #8fa4b1; font-size: 12px; }
.rule-badge strong { margin-top: 5px; color: #f3b45c; font-family: Consolas, monospace; font-size: 12px; }
.control-panel { margin-top: 14px; border-radius: 0; }
.boundary-note { border-left: 3px solid #d97706; padding: 8px 12px; background: #fff7ed; color: #9a4c08; font-size: 13px; }
.summary-grid { margin: 14px 0; }
.metric { padding: 17px 18px; background: #fff; border-top: 4px solid #167b86; box-shadow: 0 1px 4px rgba(15, 37, 52, .09); }
.metric.amber { border-color: #d97706; }.metric.red { border-color: #b42318; }.metric.slate { border-color: #64748b; }
.metric span { display: block; color: #64748b; font-size: 13px; }.metric strong { display: block; margin-top: 5px; font: 700 28px/1.1 Consolas, monospace; }
.event-table-card { border-radius: 0; }
.table-title { display: flex; justify-content: space-between; align-items: center; }.table-title div span { margin-left: 12px; color: #64748b; font-size: 13px; }.count { font: 12px Consolas, monospace; color: #64748b; }
.number { font: 600 13px Consolas, monospace; }.muted { color: #7b8b96; font-size: 12px; }
.source-kind { display: block; margin-top: 3px; }
.status-dot { display: inline-block; width: 8px; height: 8px; margin-right: 7px; border-radius: 50%; background: #d97706; }.status-dot.closed, .status-dot.verified { background: #16856b; }.status-dot.dismissed { background: #64748b; }.status-dot.investigating { background: #b42318; }
.detail-meta { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 20px; }.detail-meta div { padding: 10px; background: #f3f6f8; }.detail-meta span, .detail-meta strong { display: block; }.detail-meta span { color: #64748b; font-size: 12px; }.detail-meta strong { margin-top: 4px; }
h3 { margin: 22px 0 10px; padding-left: 9px; border-left: 3px solid #167b86; font-size: 15px; }
.hypothesis { display: flex; justify-content: space-between; gap: 12px; padding: 9px 11px; margin-bottom: 6px; background: #f7f9fa; }
.check-item { display: flex; margin: 8px 0; white-space: normal; height: auto; }
.transition-form { padding: 14px 14px 2px; background: #f3f6f8; }
.field-hint { display: block; width: 100%; margin-top: 4px; color: #7b8b96; font-size: 12px; line-height: 1.45; }
.correction-entry { display: flex; justify-content: space-between; gap: 16px; align-items: center; margin-top: 12px; padding: 12px; border: 1px solid #fed7aa; background: #fff7ed; }
.correction-entry strong, .correction-entry span { display: block; }.correction-entry span { margin-top: 4px; color: #7c5a38; font-size: 12px; }
.group-summary { margin-bottom: 12px; }
h4 { margin: 16px 0 8px; color: #334155; font-size: 14px; }
.equipment-list, .switch-list { margin-top: 12px; padding: 11px 12px; background: #f7f9fa; color: #475569; font-size: 13px; line-height: 1.7; }
.equipment-list > span { margin-right: 8px; font-weight: 700; }.equipment-list .el-tag { margin: 3px 5px 3px 0; }
.switch-list strong { display: block; margin-bottom: 4px; color: #334155; }
@media (max-width: 700px) {
  .console-header { align-items: flex-start; flex-direction: column; padding: 18px 16px; }
  .console-header h1 { font-size: 23px; }
  .control-panel :deep(.el-form), .control-panel :deep(.el-form-item) { width: 100%; margin-right: 0; }
  .control-panel :deep(.el-select), .control-panel :deep(.el-date-editor), .control-panel :deep(.el-button) { width: 100% !important; }
  .summary-grid :deep(.el-col-6) { max-width: 100%; flex: 0 0 100%; margin-bottom: 8px; }
  .table-title { align-items: flex-start; gap: 8px; flex-direction: column; }
  .table-title div span { display: block; margin: 4px 0 0; }
  .detail-meta { grid-template-columns: 1fr; }
  .correction-entry { align-items: flex-start; flex-direction: column; }
}
</style>
