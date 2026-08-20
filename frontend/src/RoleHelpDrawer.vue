<template>
  <el-drawer
    :model-value="modelValue"
    :with-header="false"
    size="520px"
    append-to-body
    class="role-help-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="help-shell">
      <header class="help-hero">
        <div>
          <span class="eyebrow">ROLE-AWARE FIELD GUIDE</span>
          <h2>本角色快速帮助</h2>
          <p>{{ profile.summary }}</p>
        </div>
        <button type="button" class="close-button" aria-label="关闭帮助" @click="close">×</button>
        <div class="role-stamp">
          <span>当前角色</span>
          <strong>{{ profile.label }}</strong>
        </div>
      </header>

      <main class="help-content">
        <section class="help-section route-section">
          <div class="section-heading">
            <span>01 / 最短路径</span>
            <h3>{{ profile.title }}</h3>
          </div>
          <div class="route-list">
            <button
              v-for="(item, index) in routes"
              :key="item.to"
              type="button"
              class="route-item"
              @click="navigate(item.to)"
            >
              <b>{{ String(index + 1).padStart(2, '0') }}</b>
              <span><strong>{{ item.label }}</strong><small>{{ item.detail }}</small></span>
              <i aria-hidden="true">→</i>
            </button>
          </div>
          <p class="role-boundary">{{ profile.boundary }}</p>
        </section>

        <section class="help-section">
          <div class="section-heading">
            <span>02 / 状态怎么理解</span>
            <h3>状态描述条件，不替代人工结论</h3>
          </div>
          <div class="status-grid">
            <div v-for="item in statuses" :key="item.label" :class="item.className">
              <strong>{{ item.label }}</strong>
              <p>{{ item.detail }}</p>
            </div>
          </div>
        </section>

        <section class="help-section">
          <div class="section-heading">
            <span>03 / 常用术语</span>
            <h3>用现场语言理解系统口径</h3>
          </div>
          <dl class="term-list">
            <div v-for="item in terms" :key="item.term">
              <dt>{{ item.term }}</dt>
              <dd>{{ item.meaning }}</dd>
            </div>
          </dl>
        </section>

        <section class="help-section blocker-section">
          <div class="section-heading inverse">
            <span>04 / 被阻断时</span>
            <h3>先补事实，不绕过控制门</h3>
          </div>
          <ul>
            <li v-for="item in blockers" :key="item.title">
              <strong>{{ item.title }}</strong>
              <span>{{ item.action }}</span>
            </li>
          </ul>
        </section>

        <div class="privacy-note">
          <strong>隐私说明</strong>
          <span>本帮助只展示本地说明和页面入口，不上传账单正文、不记录输入内容，也未启用操作遥测。</span>
        </div>
      </main>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  role: { type: String, default: 'viewer' }
})
const emit = defineEmits(['update:modelValue', 'navigate'])

const roleKind = computed(() => {
  if (props.role === 'project_manager') return 'project'
  if (props.role === 'viewer') return 'viewer'
  return 'energy'
})

const profile = computed(() => {
  if (roleKind.value === 'project') {
    return {
      label: '项目经理',
      title: '从现场待办开始，持续补全现场知识',
      summary: '只处理授权小区的线路、设备、主备切换和现场证据，不承担改账、回款或最终关闭。',
      boundary: '你可以记录排查、整改和复核事实；供电账单更正、用户回款明细、数据删除和最终关闭由能耗管理员或管理员负责。'
    }
  }
  if (roleKind.value === 'viewer') {
    return {
      label: '只读用户',
      title: '从工作台查看事实和解释边界',
      summary: '只查看月度事实、费用变化和运营汇总，不执行导入、维护或关闭操作。',
      boundary: '只读账号不承担业务写入。发现缺数或口径问题时，记录小区、月份和页面，交由能耗管理员处理。'
    }
  }
  return {
    label: props.role === 'admin' ? '系统管理员' : props.role === 'operator' ? '操作员（兼容）' : '能耗管理员',
    title: '先核对账和量，再解释变化和安排现场排查',
    summary: '按月度六步工作，不要求先学会全部高级分析页面。',
    boundary: props.role === 'admin'
      ? '业务操作尽量使用能耗管理员账号；管理员账号主要用于账号授权、审计和受控数据处理。'
      : '候选、总分表差额和费用变化都只是待核实线索；没有现场证据时，不认定偷接电、漏电或浪费。'
  }
})

const routes = computed(() => {
  if (roleKind.value === 'project') {
    return [
      { label: '处理我的现场待办', detail: '补责任人、期限、现场记录和证据编号。', to: '/anomaly-events' },
      { label: '维护线路与设备', detail: '把已经确认的线路、设备和运行方式写回系统。', to: '/field-knowledge' },
      { label: '查看本小区费用变化', detail: '理解为何到现场核对，不把费用变化当成责任结论。', to: '/pilot-analysis' },
      { label: '返回本月工作台', detail: '确认当前范围还有哪些现场事项未收口。', to: '/' }
    ]
  }
  if (roleKind.value === 'viewer') {
    return [
      { label: '查看本月工作台', detail: '先看事实完整性、费用和未完成事项。', to: '/' },
      { label: '查看费用变化', detail: '查看电量、有效单价和计费期间拆解。', to: '/pilot-analysis' },
      { label: '查看多小区总览', detail: '按小区和月份查看运营汇总，不执行写入。', to: '/portfolio-dashboard' }
    ]
  }
  const items = [
    { label: '准备供电账单', detail: '下载模板或上传自定义表格，必须先预览。', to: '/imports' },
    { label: '核对用户台账', detail: '分开核对应收、实际回款和总分表差额。', to: '/recovery-ledger' },
    { label: '解释费用变化', detail: '先拆电量、有效单价和计费期间，再看现场背景。', to: '/pilot-analysis' },
    { label: '处理排查候选', detail: '把待核实事项交给现场并跟踪证据。', to: '/anomaly-events' }
  ]
  if (props.role === 'admin') items.push({ label: '账号与操作审计', detail: '只在授权、停用账号或追溯写操作时使用。', to: '/admin' })
  return items
})

const statuses = [
  { label: '事实齐全', detail: '完成分析所需的账单或台账事实已具备。', className: 'complete' },
  { label: '可继续', detail: '可以进入下一步，但原因或月结尚未人工确认。', className: 'ready' },
  { label: '待处理', detail: '已有明确缺项、未回款、差额或现场待办。', className: 'attention' },
  { label: '被阻断', detail: '数据不足或服务不可用，不能据此继续下结论。', className: 'blocked' }
]

const commonTerms = [
  { term: '排查候选', meaning: '由规则筛出的待核实事项，不是偷电、漏电或浪费的认定。' },
  { term: '逻辑线路', meaning: '按实际供电对象理解的一条线路，可挂多台设备，也可由独立表或主备组合供电。' },
  { term: '供电组合', meaning: '服务同一批设备、约定瞬时互斥的主供与备供；保留两表明细，按组合分析总负荷。' },
  { term: '证据编号', meaning: '现场照片、工单、配电图或运行记录在受控档案中的编号或相对位置，不粘贴敏感正文。' }
]

const terms = computed(() => {
  if (roleKind.value === 'project') return commonTerms
  return [
    ...commonTerms,
    { term: '有效单价', meaning: '本期电费 ÷ 本期电量，用于识别费率、峰谷或账单结构变化，不等同于目录电价。' },
    { term: '计费期间影响', meaning: '本月与对比月计费天数不同带来的金额变化，需要先核对起止日期。' },
    { term: '待解释电量差额', meaning: '供电结算总表电量减用户内部表电量合计，可能来自期间、倍率、换表、线损或漏登分表。' },
    { term: '物业净负担', meaning: '所选账期供电成本减实际回款；应收不能替代实际到账。' }
  ]
})

const blockers = computed(() => {
  const first = roleKind.value === 'project'
    ? { title: '没有可用小区', action: '联系管理员确认项目经理账号是否绑定了唯一试点小区。' }
    : roleKind.value === 'viewer'
      ? { title: '没有可用小区', action: '联系管理员确认只读范围和小区授权。' }
      : { title: '没有可用小区', action: '请管理员先建立小区并确认当前账号权限，再开始导入。' }
  const noFacts = roleKind.value === 'energy'
    ? { title: '没有本月事实', action: '进入统一导入，先补本月和对比月供电账单；确认前核对小区、表号和月份。' }
    : { title: '没有本月事实', action: '把小区和月份反馈给能耗管理员，不自行改账或绕过数据资格门。' }
  return [
    first,
    noFacts,
    { title: '对比月不完整', action: '补齐基期事实后再看环比；不使用不完整基期推断异常。' },
    { title: '线路尚未映射', action: '成本仍计入，但线路和设备解释要标为待补，不静默归到其他线路。' },
    { title: '出现 403 或无权限', action: '这是角色边界；不要通过改网址绕过，交给有权限角色处理。' },
    { title: '总分表存在差额', action: '先查期间、倍率、换表、正常线损和漏登分表，不直接定性。' }
  ]
})

const close = () => emit('update:modelValue', false)
const navigate = (path) => {
  emit('navigate', path)
  close()
}
</script>

<style scoped>
.help-shell {
  --ink: #142d36;
  --teal: #176c72;
  --amber: #d88a1d;
  min-height: 100%;
  color: var(--ink);
  background: #f2f0e9;
  font-family: "Microsoft YaHei UI", "PingFang SC", sans-serif;
}
.help-hero { position: relative; padding: 30px 66px 28px 30px; color: #f6fbfa; background: linear-gradient(112deg,#102933,#174b52 72%,#176c72); border-left: 6px solid var(--amber); }
.eyebrow,.section-heading > span { color: #eeb45d; font: 700 10px Bahnschrift,sans-serif; letter-spacing: .18em; }
.help-hero h2 { margin: 9px 0 7px; font-size: 27px; letter-spacing: .03em; }
.help-hero p { color: #c6d7d8; font-size: 12px; line-height: 1.7; }
.close-button { position: absolute; top: 17px; right: 18px; width: 34px; height: 34px; color: #d8e5e5; background: transparent; border: 1px solid rgba(255,255,255,.2); cursor: pointer; font-size: 22px; line-height: 1; }
.close-button:hover { color: #fff; border-color: rgba(255,255,255,.5); }
.role-stamp { display: flex; align-items: baseline; gap: 9px; margin-top: 19px; }
.role-stamp span { color: #87adb0; font-size: 10px; letter-spacing: .1em; }
.role-stamp strong { color: #f2c57f; font-size: 13px; }
.help-content { padding: 15px; }
.help-section { margin-bottom: 14px; padding: 20px; background: #fff; border: 1px solid #d9e1e1; }
.section-heading h3 { margin: 6px 0 15px; font-size: 17px; line-height: 1.45; }
.route-list { display: grid; gap: 7px; }
.route-item { display: grid; grid-template-columns: 34px 1fr auto; gap: 10px; align-items: center; width: 100%; padding: 11px; text-align: left; background: #f5f7f5; border: 1px solid #dfe6e4; cursor: pointer; }
.route-item:hover { background: #edf5f4; border-color: #a9c9c8; transform: translateX(2px); }
.route-item > b { color: #9aabad; font: 700 15px Bahnschrift,monospace; }
.route-item span,.route-item strong,.route-item small { display: block; }
.route-item strong { font-size: 12px; }
.route-item small { margin-top: 3px; color: #6b7d82; font-size: 10px; line-height: 1.5; }
.route-item > i { color: var(--amber); font-style: normal; font-weight: 700; }
.role-boundary { margin-top: 12px; padding: 10px 12px; color: #6d5a3c; background: #fff7e8; border-left: 3px solid var(--amber); font-size: 10px; line-height: 1.65; }
.status-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }
.status-grid > div { padding: 11px; border-top: 3px solid; background: #f7f8f6; }
.status-grid strong { font-size: 11px; }
.status-grid p { margin-top: 5px; color: #6b7d82; font-size: 10px; line-height: 1.55; }
.status-grid .complete { border-color: #2a8b77; }.status-grid .ready { border-color: #277c92; }.status-grid .attention { border-color: var(--amber); }.status-grid .blocked { border-color: #b64b3c; }
.term-list > div { display: grid; grid-template-columns: 104px 1fr; gap: 12px; padding: 11px 0; border-top: 1px solid #e5e9e7; }
.term-list > div:first-child { border-top: 0; }
.term-list dt { color: #265c63; font-size: 11px; font-weight: 700; }
.term-list dd { color: #687a80; font-size: 10px; line-height: 1.65; }
.blocker-section { color: #f3f8f7; background: #173942; border-color: #173942; }
.section-heading.inverse h3 { color: #fff; }
.blocker-section ul { list-style: none; }
.blocker-section li { display: grid; grid-template-columns: 116px 1fr; gap: 12px; padding: 10px 0; border-top: 1px solid rgba(255,255,255,.1); }
.blocker-section li:first-child { border-top: 0; }
.blocker-section li strong { color: #f2c276; font-size: 11px; }
.blocker-section li span { color: #c0d1d3; font-size: 10px; line-height: 1.6; }
.privacy-note { display: flex; gap: 10px; padding: 13px 15px; color: #62757a; background: #e7ece8; border: 1px solid #d3ddd8; font-size: 10px; line-height: 1.6; }
.privacy-note strong { flex: 0 0 auto; color: #284f55; }
.route-item,.close-button { transition: .16s ease; }
@media(max-width:700px){.help-hero{padding:24px 55px 22px 21px}.help-hero h2{font-size:24px}.help-content{padding:10px}.help-section{padding:16px}.status-grid{grid-template-columns:1fr}.term-list>div,.blocker-section li{grid-template-columns:1fr;gap:4px}.privacy-note{flex-direction:column}.route-item{grid-template-columns:29px 1fr auto}}
</style>
