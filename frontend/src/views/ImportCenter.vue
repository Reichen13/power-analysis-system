<template>
  <div class="import-center">
    <section class="import-hero">
      <div>
        <div class="eyebrow">CONTROLLED DATA INTAKE</div>
        <h1>统一导入中心</h1>
        <p>先选择“我要导入什么”，再下载模板、预览校验、确认写入。所有导入都不会跳过预览直接落库。</p>
      </div>
      <div class="safety-mark">
        <span>安全顺序</span>
        <strong>模板 → 预览 → 确认</strong>
        <small>错误行存在时整批不写入</small>
      </div>
    </section>

    <section class="context-strip">
      <div>
        <span>当前导入范围</span>
        <strong>{{ selectedCommunity?.name || '请选择小区' }}</strong>
      </div>
      <el-select
        v-model="communityId"
        filterable
        placeholder="选择试点小区"
        class="community-select"
        :loading="communitiesLoading"
        :disabled="communitiesLoading || !communities.length"
      >
        <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
      </el-select>
      <p>选择范围会带入后续向导，仍需在预览页核对文件中的小区、表号和月份。</p>
    </section>

    <el-alert
      v-if="pageMessage"
      :title="pageMessage"
      type="warning"
      :closable="false"
      show-icon
      class="context-alert"
    />

    <section class="intake-grid">
      <article class="intake-card power-card">
        <div class="card-number">01</div>
        <div class="card-label">SUPPLY BILL</div>
        <h2>供电账单与月度电量</h2>
        <p>用于供电边界表、独立结算表及主备物理表的月度电量、电费、计费期间、倍率和示数。</p>
        <div class="field-tags">
          <span>电表编号</span><span>费用月份</span><span>电量</span><span>电费</span><span>计费期间</span>
        </div>
        <div class="card-boundary">
          <strong>写入边界</strong>
          <span>同一电表同一月份存在事实时不会静默覆盖；更正必须保留原因与版本。</span>
        </div>
        <div class="card-actions">
          <el-button :loading="downloading === 'power'" @click="downloadPowerTemplate">下载 Excel 模板</el-button>
          <el-button type="primary" :disabled="!communityId || communitiesLoading" @click="openPowerWizard">进入供电账单向导</el-button>
        </div>
      </article>

      <article class="intake-card recovery-card">
        <div class="card-number">02</div>
        <div class="card-label">CUSTOMER LEDGER</div>
        <h2>用户抄表、应收与实际回款</h2>
        <p>用于一块供电结算表下多个用户的内部抄表、月度应收和多笔实际到账，保留每笔流水。</p>
        <div class="field-tags">
          <span>结算总表</span><span>用户</span><span>内部表</span><span>应收</span><span>多笔回款</span>
        </div>
        <div class="card-boundary">
          <strong>对账边界</strong>
          <span>总分表差额只作为待解释事项；应收与回款分开，一笔应收允许对应多笔到账。</span>
        </div>
        <div class="card-actions">
          <el-button :loading="downloading === 'recovery'" @click="downloadRecoveryTemplate">下载 Excel 模板</el-button>
          <el-button type="primary" :disabled="!communityId || communitiesLoading" @click="openRecoveryWizard">进入用户台账向导</el-button>
        </div>
      </article>
    </section>

    <section class="three-gates">
      <div class="section-heading">
        <span>THREE CONTROL GATES</span>
        <h2>每次导入都经过三道门</h2>
      </div>
      <div class="gate-grid">
        <div><b>1</b><strong>选择与映射</strong><p>标准模板自动识别；自定义 Excel/CSV 必须人工确认字段对应关系。</p></div>
        <div><b>2</b><strong>逐行预览</strong><p>查看有效行、错误行、来源 Sheet、文件校验值及拟新增对象。</p></div>
        <div><b>3</b><strong>整批确认</strong><p>存在无效行时禁止确认；成功后返回本月工作台继续下一步。</p></div>
      </div>
    </section>

    <section class="legacy-strip">
      <div class="legacy-tag">历史兼容</div>
      <div>
        <strong>旧版“代收代付”入口仍保留，但不再作为新业务默认入口</strong>
        <p>仅在核对存量 IncomeRecord 或迁移历史月份时使用。新月份统一进入“用户抄表、应收与实际回款”。</p>
      </div>
      <el-button plain @click="router.push('/income')">进入旧版入口</el-button>
    </section>

    <el-alert
      title="Excel 文件不会在网页内直接预览"
      description="点击下载后，请在浏览器下载列表或系统“下载”文件夹中打开；正式导入前保留原始文件副本。"
      type="info"
      :closable="false"
      show-icon
      class="download-note"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { analysisApi, communityApi, recoveryLedgerApi } from '@/api'
import { downloadXlsx } from '@/utils/download'

const route = useRoute()
const router = useRouter()
const communities = ref([])
const communityId = ref(null)
const downloading = ref('')
const communitiesLoading = ref(false)
const pageMessage = ref('')
const selectedCommunity = computed(() => communities.value.find(item => item.id === communityId.value))

const withScope = (path, type) => router.push({
  path,
  query: {
    community_id: communityId.value,
    record_month: typeof route.query.record_month === 'string' ? route.query.record_month : undefined,
    open_import: type
  }
})

const openPowerWizard = () => withScope('/meter', 'power')
const openRecoveryWizard = () => withScope('/recovery-ledger', 'recovery')

const downloadPowerTemplate = async () => {
  downloading.value = 'power'
  try {
    const response = await analysisApi.downloadTemplate()
    await downloadXlsx(response, '用电数据导入模板.xlsx')
    ElMessage.success('已开始下载供电账单模板')
  } catch (error) {
    ElMessage.error(error.message || '模板下载失败')
  } finally {
    downloading.value = ''
  }
}

const downloadRecoveryTemplate = async () => {
  downloading.value = 'recovery'
  try {
    const response = await recoveryLedgerApi.downloadTemplate()
    await downloadXlsx(response, '用户月度抄表与回款导入模板.xlsx')
    ElMessage.success('已开始下载用户台账模板')
  } catch (error) {
    ElMessage.error(error.message || '模板下载失败')
  } finally {
    downloading.value = ''
  }
}

onMounted(async () => {
  communitiesLoading.value = true
  try {
    const result = await communityApi.list({ page_size: 200 })
    if (result.success === false) throw new Error(result.message || '小区列表加载失败')
    communities.value = result.data || []
    const requested = Number(route.query.community_id)
    communityId.value = communities.value.some(item => item.id === requested)
      ? requested
      : communities.value[0]?.id || null
    if (!communityId.value) pageMessage.value = '当前账号没有可用小区。请联系系统管理员确认小区台账和访问权限；模板仍可下载，但不能进入写入向导。'
  } catch (error) {
    const reason = error.response?.data?.message || error.message || '小区列表加载失败'
    pageMessage.value = `${reason}。请先重试；如持续失败，请联系管理员并提供发生时间。`
    ElMessage.error(pageMessage.value)
  } finally {
    communitiesLoading.value = false
  }
})
</script>

<style scoped>
.import-center {
  --ink: #142e37;
  --teal: #176d73;
  --amber: #d88a1d;
  --paper: #f4f1e9;
  color: var(--ink);
  font-family: "Microsoft YaHei UI", "PingFang SC", sans-serif;
}
.import-hero { display: grid; grid-template-columns: minmax(0,1fr) 300px; gap: 40px; padding: 32px 38px; color: #f8fbfb; background: linear-gradient(105deg,#102832 0%,#174650 72%,#176d73 100%); border-left: 7px solid var(--amber); }
.eyebrow,.section-heading span { color: #f0b65d; font: 700 11px Bahnschrift,sans-serif; letter-spacing: .18em; }.import-hero h1 { margin: 9px 0; font-size: 34px; }.import-hero p { max-width: 760px; color: #c8d7da; font-size: 14px; line-height: 1.75; }
.safety-mark { display: flex; flex-direction: column; justify-content: center; padding: 19px 22px; background: rgba(4,22,28,.27); border: 1px solid rgba(255,255,255,.16); }.safety-mark span,.safety-mark small { color: #9ebfc2; font-size: 11px; }.safety-mark strong { margin: 9px 0; color: #fff; font: 700 17px Bahnschrift,"Microsoft YaHei UI",sans-serif; letter-spacing: .04em; }
.context-strip { display: grid; grid-template-columns: minmax(190px,1fr) 280px minmax(280px,1.4fr); gap: 18px; align-items: center; padding: 15px 20px; background: #fff; border-bottom: 1px solid #dbe3e4; box-shadow: 0 3px 12px rgba(17,45,55,.06); }.context-strip span,.context-strip strong { display: block; }.context-strip span { color: #71858c; font-size: 10px; letter-spacing: .12em; }.context-strip strong { margin-top: 3px; font-size: 14px; }.context-strip p { color: #74858b; font-size: 11px; line-height: 1.55; }.community-select { width: 100%; }
.context-alert { margin-top: 14px; }
.intake-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 14px; }.intake-card { position: relative; min-height: 460px; padding: 28px; overflow: hidden; background: #fff; border: 1px solid #dbe4e5; }.intake-card::after { content: ""; position: absolute; right: -70px; top: -70px; width: 190px; height: 190px; border: 22px solid rgba(23,109,115,.045); border-radius: 50%; }.recovery-card::after { border-color: rgba(216,138,29,.065); }
.card-number { color: #c9d3d5; font: 700 48px/1 Bahnschrift,Consolas,monospace; }.card-label { margin-top: 8px; color: var(--teal); font: 700 10px Bahnschrift,sans-serif; letter-spacing: .18em; }.recovery-card .card-label { color: #a8660a; }.intake-card h2 { margin: 10px 0 9px; font-size: 23px; }.intake-card > p { max-width: 680px; color: #62767e; font-size: 13px; line-height: 1.75; }
.field-tags { display: flex; flex-wrap: wrap; gap: 7px; margin: 20px 0; }.field-tags span { padding: 5px 8px; color: #315b63; background: #edf5f5; border: 1px solid #dbe9e9; font-size: 11px; }.recovery-card .field-tags span { color: #775019; background: #fbf4e8; border-color: #f1dfc1; }
.card-boundary { min-height: 92px; padding: 13px 15px; background: var(--paper); border-left: 3px solid var(--teal); }.recovery-card .card-boundary { border-color: var(--amber); }.card-boundary strong,.card-boundary span { display: block; }.card-boundary strong { font-size: 12px; }.card-boundary span { margin-top: 5px; color: #6d7d82; font-size: 11px; line-height: 1.65; }
.card-actions { position: absolute; left: 28px; right: 28px; bottom: 27px; display: flex; gap: 8px; }.card-actions :deep(.el-button) { flex: 1; margin-left: 0; }
.three-gates { margin-top: 14px; padding: 24px 28px; background: var(--paper); border: 1px solid #e2ddd2; }.section-heading h2 { margin: 6px 0 18px; font-size: 20px; }.gate-grid { display: grid; grid-template-columns: repeat(3,1fr); gap: 1px; background: #d5d9d5; }.gate-grid > div { display: grid; grid-template-columns: 40px 1fr; padding: 18px; background: #fff; }.gate-grid b { grid-row: 1 / 3; color: #b8c5c6; font: 700 28px Bahnschrift,monospace; }.gate-grid strong { font-size: 14px; }.gate-grid p { margin-top: 6px; color: #6c7d82; font-size: 11px; line-height: 1.6; }
.legacy-strip { display: grid; grid-template-columns: auto 1fr auto; gap: 16px; align-items: center; margin-top: 14px; padding: 16px 18px; background: #fff8ed; border: 1px solid #efd7b2; }.legacy-tag { padding: 6px 9px; color: #87530e; background: #f2d7ac; font-size: 11px; font-weight: 700; }.legacy-strip strong,.legacy-strip p { display: block; }.legacy-strip strong { font-size: 13px; }.legacy-strip p { margin-top: 4px; color: #806e55; font-size: 11px; line-height: 1.5; }.download-note { margin-top: 14px; }
@media(max-width:1050px){.intake-grid{grid-template-columns:1fr}.intake-card{min-height:430px}.context-strip{grid-template-columns:1fr 1fr}.context-strip p{grid-column:1/-1}.gate-grid{grid-template-columns:1fr}.import-hero{grid-template-columns:1fr}}
@media(max-width:700px){.import-hero{padding:24px 19px;gap:20px}.import-hero h1{font-size:28px}.context-strip{grid-template-columns:1fr}.context-strip p{grid-column:auto}.intake-card{min-height:535px;padding:22px}.card-actions{left:22px;right:22px;bottom:22px;flex-direction:column}.legacy-strip{grid-template-columns:1fr}.legacy-strip :deep(.el-button){width:100%}}
</style>
