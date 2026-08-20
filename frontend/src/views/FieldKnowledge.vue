<template>
  <div class="field-knowledge">
    <section class="hero">
      <div><div class="eyebrow">FIELD KNOWLEDGE LOOP</div><h1>线路、设备与主备切换</h1><p>把现场排查过程中确认的线路关系、设备清单、季节性、运行方式和变更持续沉淀为可复用知识。</p></div>
      <div class="hero-actions">
        <el-button @click="openLine">新增线路</el-button>
        <el-button type="primary" @click="openEquipment()">登记设备</el-button>
        <el-button type="warning" @click="openSwitch">登记主备切换</el-button>
      </div>
    </section>

    <el-card shadow="never" class="filters">
      <el-form :inline="true">
        <el-form-item label="试点小区"><el-select v-model="communityId" style="width: 220px" @change="load"><el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" /></el-select></el-form-item>
        <el-form-item><el-button :loading="loading" @click="load">刷新现场知识</el-button></el-form-item>
      </el-form>
      <el-alert title="供电组合中的主供与备供服务同一批设备、瞬时互斥；月内两表有量不代表同时运行。" type="info" :closable="false" show-icon />
    </el-card>

    <div v-if="overview.lines?.length" class="line-list" v-loading="loading">
      <el-card v-for="line in overview.lines" :key="line.id" shadow="never" class="line-card">
        <template #header>
          <div class="line-heading">
            <div><span class="line-code">{{ line.code }}</span><strong>{{ line.name }}</strong><el-tag :type="line.source_type === 'unassigned' ? 'warning' : 'success'">{{ sourceLabel(line.source_type) }}</el-tag></div>
            <div class="line-actions">
              <el-button v-if="line.source_type === 'unassigned'" size="small" @click="openGroup(line)">建立主备组合</el-button>
              <el-button size="small" type="primary" plain @click="openEquipment(line)">添加设备</el-button>
            </div>
          </div>
        </template>

        <div class="source-panel" :class="{ pending: line.source_type === 'unassigned' }">
          <template v-if="line.supply_group">
            <div><span>供电组合</span><strong>{{ line.supply_group.name }}</strong><small>{{ line.supply_group.code }} · 瞬时互斥</small></div>
            <div v-for="member in line.supply_group.members" :key="member.id"><span>{{ member.supply_role === 'primary' ? '主供电表' : '备供电表' }}</span><strong>{{ member.meter_no }}</strong><small>物理明细保留，线路按组合合计</small></div>
            <div><span>切换记录</span><strong>{{ line.supply_group.switch_events.length }} 次</strong><small>{{ latestSwitch(line.supply_group.switch_events) }}</small></div>
          </template>
          <template v-else-if="line.standalone_meter_id"><div><span>独立电表</span><strong>{{ line.standalone_meter_no }}</strong><small>直接作为该逻辑线路的分析来源</small></div></template>
          <template v-else><div><span>待完善</span><strong>尚未绑定供电来源</strong><small>请选择独立电表，或建立主备供电组合</small></div></template>
        </div>

        <el-table :data="line.equipment" border size="small" class="equipment-table">
          <el-table-column prop="name" label="设备" min-width="130" />
          <el-table-column prop="equipment_type" label="类型" width="110" />
          <el-table-column label="数量" width="90"><template #default="{ row }">{{ row.quantity }} {{ row.unit }}</template></el-table-column>
          <el-table-column prop="seasonal_pattern" label="季节性" min-width="180"><template #default="{ row }">{{ row.seasonal_pattern || '待现场补充' }}</template></el-table-column>
          <el-table-column prop="operating_mode" label="运行方式" min-width="180"><template #default="{ row }">{{ row.operating_mode || '待现场补充' }}</template></el-table-column>
          <el-table-column label="变更" width="90"><template #default="{ row }"><el-badge :value="row.changes?.length || 0" type="primary"><el-button link type="primary" @click="openChange(row)">记录</el-button></el-badge></template></el-table-column>
        </el-table>
        <el-empty v-if="!line.equipment.length" description="尚未登记设备；一次排查可先补一项，不要求一次填完。" :image-size="50" />

        <div v-if="line.supply_group?.switch_events.length" class="switch-history">
          <strong>最近切换</strong>
          <span v-for="item in [...line.supply_group.switch_events].reverse().slice(0, 3)" :key="item.id">{{ formatDateTime(item.switched_at) }} · {{ item.from_meter_no }} → {{ item.to_meter_no }} · {{ item.reason }}</span>
        </div>
      </el-card>
    </div>

    <el-empty v-else-if="!loading" description="尚未建立逻辑线路。先从一条最熟悉的线路开始。"><el-button type="primary" @click="openLine">新增第一条线路</el-button></el-empty>

    <el-dialog v-model="lineDialog" title="新增逻辑线路" width="560px">
      <el-form :model="lineForm" label-width="105px">
        <el-form-item label="线路编码"><el-input v-model="lineForm.code" placeholder="如 L-PUMP-01" /></el-form-item>
        <el-form-item label="线路名称"><el-input v-model="lineForm.name" placeholder="按现场识别名称填写" /></el-form-item>
        <el-form-item label="独立电表"><el-select v-model="lineForm.standalone_meter_id" clearable filterable placeholder="主备线路请先留空" style="width:100%"><el-option v-for="meter in unassignedMeters" :key="meter.id" :label="`${meter.meter_no} · ${meter.meter_type}`" :value="meter.id" /></el-select></el-form-item>
        <el-form-item label="说明"><el-input v-model="lineForm.description" type="textarea" :rows="3" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="lineDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveLine">保存线路</el-button></template>
    </el-dialog>

    <el-dialog v-model="groupDialog" title="建立主备供电组合" width="620px">
      <el-alert title="仅用于服务同一批设备且瞬时互斥的主供/备供。" type="warning" :closable="false" style="margin-bottom:14px" />
      <el-form :model="groupForm" label-width="105px">
        <el-form-item label="逻辑线路"><el-input :model-value="selectedLine?.name" disabled /></el-form-item>
        <el-form-item label="组合编码"><el-input v-model="groupForm.code" /></el-form-item>
        <el-form-item label="组合名称"><el-input v-model="groupForm.name" /></el-form-item>
        <el-form-item label="主供电表"><el-select v-model="groupForm.primary_meter_id" filterable style="width:100%"><el-option v-for="meter in unassignedMeters" :key="meter.id" :label="`${meter.meter_no} · ${meter.meter_type}`" :value="meter.id" /></el-select></el-form-item>
        <el-form-item label="备供电表"><el-select v-model="groupForm.backup_meter_id" filterable style="width:100%"><el-option v-for="meter in unassignedMeters" :key="meter.id" :label="`${meter.meter_no} · ${meter.meter_type}`" :value="meter.id" /></el-select></el-form-item>
      </el-form>
      <template #footer><el-button @click="groupDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveGroup">保存组合</el-button></template>
    </el-dialog>

    <el-dialog v-model="equipmentDialog" title="登记线路设备" width="640px">
      <el-form :model="equipmentForm" label-width="105px">
        <el-form-item label="逻辑线路"><el-select v-model="equipmentForm.logical_line_id" style="width:100%"><el-option v-for="line in overview.lines" :key="line.id" :label="`${line.code} · ${line.name}`" :value="line.id" /></el-select></el-form-item>
        <el-form-item label="设备名称"><el-input v-model="equipmentForm.name" /></el-form-item>
        <el-form-item label="设备类型"><el-input v-model="equipmentForm.equipment_type" placeholder="如水泵、照明、电梯、空调" /></el-form-item>
        <el-form-item label="数量/单位"><div class="inline-fields"><el-input-number v-model="equipmentForm.quantity" :min="0.01" :precision="2" /><el-input v-model="equipmentForm.unit" /></div></el-form-item>
        <el-form-item label="季节性"><el-input v-model="equipmentForm.seasonal_pattern" placeholder="如夏季高负荷、冬季停用、全年稳定" /></el-form-item>
        <el-form-item label="运行方式"><el-input v-model="equipmentForm.operating_mode" type="textarea" :rows="2" placeholder="如24小时、时控、感应、轮换、按需启停" /></el-form-item>
        <el-form-item label="建档说明"><el-input v-model="equipmentForm.change_details" placeholder="信息来自何次巡检或现场人员" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="equipmentDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveEquipment">保存设备</el-button></template>
    </el-dialog>

    <el-dialog v-model="changeDialog" title="补充设备变更记录" width="600px">
      <el-form :model="changeForm" label-width="105px">
        <el-form-item label="设备"><el-input :model-value="selectedEquipment?.name" disabled /></el-form-item>
        <el-form-item label="生效日期"><el-date-picker v-model="changeForm.effective_date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="变更类型"><el-input v-model="changeForm.change_type" placeholder="增减设备、运行方式、季节策略、维修等" /></el-form-item>
        <el-form-item label="变更说明"><el-input v-model="changeForm.details" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="异常事件ID"><el-input v-model="changeForm.anomaly_event_id" clearable placeholder="如本次排查来源于异常，可选填" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="changeDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveChange">保存变更</el-button></template>
    </el-dialog>

    <el-dialog v-model="switchDialog" title="登记主备切换" width="640px">
      <el-form :model="switchForm" label-width="105px">
        <el-form-item label="供电组合"><el-select v-model="switchForm.supply_group_id" style="width:100%" @change="syncSwitchMembers"><el-option v-for="group in supplyGroups" :key="group.id" :label="`${group.code} · ${group.name}`" :value="group.id" /></el-select></el-form-item>
        <el-form-item label="切换时间"><el-date-picker v-model="switchForm.switched_at" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width:100%" /></el-form-item>
        <el-form-item label="从 / 到"><div class="inline-fields"><el-select v-model="switchForm.from_meter_id"><el-option v-for="member in activeGroupMembers" :key="member.id" :label="`${member.supply_role === 'primary' ? '主供' : '备供'} ${member.meter_no}`" :value="member.meter_id" /></el-select><el-select v-model="switchForm.to_meter_id"><el-option v-for="member in activeGroupMembers" :key="member.id" :label="`${member.supply_role === 'primary' ? '主供' : '备供'} ${member.meter_no}`" :value="member.meter_id" /></el-select></div></el-form-item>
        <el-form-item label="切换原因"><el-input v-model="switchForm.reason" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="证据位置"><el-input v-model="switchForm.evidence_reference" placeholder="巡检单、照片目录或工单编号" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="switchDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveSwitch">保存切换</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, fieldKnowledgeApi } from '@/api'

const today = new Date().toISOString().slice(0,10)
const nowLocal = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0,19) }
const loading = ref(false), saving = ref(false)
const communities = ref([]), communityId = ref(null), overview = ref({ lines: [], available_meters: [] })
const lineDialog = ref(false), groupDialog = ref(false), equipmentDialog = ref(false), changeDialog = ref(false), switchDialog = ref(false)
const selectedLine = ref(null), selectedEquipment = ref(null)
const lineForm = ref({ code:'', name:'', standalone_meter_id:null, description:'' })
const groupForm = ref({ code:'', name:'', primary_meter_id:null, backup_meter_id:null, mutual_exclusion:true })
const equipmentForm = ref({ logical_line_id:null, name:'', equipment_type:'', quantity:1, unit:'台', seasonal_pattern:'', operating_mode:'', change_details:'' })
const changeForm = ref({ effective_date:today, change_type:'现场信息补充', details:'', anomaly_event_id:'' })
const switchForm = ref({ supply_group_id:null, switched_at:nowLocal(), from_meter_id:null, to_meter_id:null, reason:'', evidence_reference:'' })
const unassignedMeters = computed(() => overview.value.available_meters?.filter(item => item.assigned_source === 'unassigned') || [])
const supplyGroups = computed(() => (overview.value.lines || []).map(item => item.supply_group).filter(Boolean))
const activeGroup = computed(() => supplyGroups.value.find(item => item.id === switchForm.value.supply_group_id))
const activeGroupMembers = computed(() => activeGroup.value?.members || [])

const load = async () => {
  if (!communityId.value) return
  loading.value = true
  try { const result = await fieldKnowledgeApi.overview({ community_id: communityId.value }); overview.value = result.data || { lines:[], available_meters:[] } }
  finally { loading.value = false }
}
const openLine = () => { lineForm.value={code:'',name:'',standalone_meter_id:null,description:''}; lineDialog.value=true }
const openGroup = (line) => { selectedLine.value=line; groupForm.value={code:`SG-${line.code}`,name:`${line.name}主备供`,primary_meter_id:null,backup_meter_id:null,mutual_exclusion:true}; groupDialog.value=true }
const openEquipment = (line=null) => { equipmentForm.value={logical_line_id:line?.id || overview.value.lines?.[0]?.id || null,name:'',equipment_type:'',quantity:1,unit:'台',seasonal_pattern:'',operating_mode:'',change_details:''}; equipmentDialog.value=true }
const openChange = (equipment) => { selectedEquipment.value=equipment; changeForm.value={effective_date:today,change_type:'现场信息补充',details:'',anomaly_event_id:''}; changeDialog.value=true }
const openSwitch = () => { switchForm.value={supply_group_id:supplyGroups.value[0]?.id || null,switched_at:nowLocal(),from_meter_id:null,to_meter_id:null,reason:'',evidence_reference:''}; syncSwitchMembers(); switchDialog.value=true }
const syncSwitchMembers = () => { const members=activeGroupMembers.value; switchForm.value.from_meter_id=members.find(item=>item.supply_role==='primary')?.meter_id || null; switchForm.value.to_meter_id=members.find(item=>item.supply_role==='backup')?.meter_id || null }
const perform = async (callback, close) => { saving.value=true; try { const result=await callback(); if(result.success){ ElMessage.success('已保存'); close.value=false; await load() } } finally { saving.value=false } }
const saveLine = () => perform(() => fieldKnowledgeApi.createLine({...lineForm.value,community_id:communityId.value}), lineDialog)
const saveGroup = () => perform(() => fieldKnowledgeApi.createSupplyGroup({...groupForm.value,logical_line_id:selectedLine.value.id}), groupDialog)
const saveEquipment = () => perform(() => fieldKnowledgeApi.createEquipment(equipmentForm.value), equipmentDialog)
const saveChange = () => perform(() => fieldKnowledgeApi.addEquipmentChange(selectedEquipment.value.id,{...changeForm.value,anomaly_event_id:changeForm.value.anomaly_event_id || undefined}), changeDialog)
const saveSwitch = () => perform(() => fieldKnowledgeApi.recordSwitch(switchForm.value), switchDialog)
const sourceLabel = (value) => ({supply_group:'主备供电组合',standalone_meter:'独立电表',unassigned:'待绑定供电来源'}[value] || value)
const latestSwitch = (events) => events.length ? `最近 ${formatDateTime(events[events.length-1].switched_at)}` : '尚无切换记录'
const formatDateTime = (value) => value ? String(value).replace('T',' ').slice(0,16) : '-'

onMounted(async()=>{ const result=await communityApi.list({page_size:200}); communities.value=result.data||[]; if(communities.value.length) communityId.value=communities.value[0].id; await load() })
</script>

<style scoped>
.field-knowledge{color:#142b36}.hero{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;padding:24px 28px;color:#fff;background:linear-gradient(120deg,#102733,#17414d 70%,#1b676c);border-left:6px solid #2ca3a0}.eyebrow{color:#72d4d1;font-size:11px;font-weight:700;letter-spacing:.17em}.hero h1{margin:6px 0 8px;font-size:28px}.hero p{max-width:760px;color:#c9d7dc;line-height:1.7}.hero-actions{display:flex;flex-wrap:wrap;justify-content:flex-end}.filters{margin-top:14px;border-radius:0}.filters :deep(.el-card__body){display:grid;grid-template-columns:auto 1fr;align-items:center;gap:18px;padding-bottom:4px}.line-list{display:grid;gap:14px;margin-top:14px}.line-card{border-radius:0}.line-heading{display:flex;justify-content:space-between;align-items:center;gap:16px}.line-heading>div:first-child{display:flex;align-items:center;gap:10px}.line-code{padding:4px 7px;color:#32636a;background:#e7f1f2;font:700 12px Consolas,monospace}.line-actions{display:flex}.source-panel{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;margin-bottom:12px;background:#dce5e8}.source-panel>div{padding:12px;background:#f7fafb}.source-panel span,.source-panel small{display:block;color:#71818a;font-size:12px}.source-panel strong{display:block;margin:5px 0}.source-panel.pending{grid-template-columns:1fr;background:#f4dfbd}.equipment-table{margin-top:8px}.switch-history{display:grid;gap:5px;margin-top:12px;padding:10px 12px;background:#fff8ed;border-left:3px solid #d99225}.switch-history span{color:#77572f;font-size:12px}.inline-fields{display:grid;width:100%;grid-template-columns:1fr 1fr;gap:10px}
@media(max-width:1000px){.hero{align-items:flex-start;flex-direction:column}.source-panel{grid-template-columns:repeat(2,1fr)}}
@media(max-width:700px){.hero{padding:18px 16px}.hero h1{font-size:23px}.hero-actions{display:grid;width:100%;grid-template-columns:1fr}.hero-actions :deep(.el-button){width:100%;margin-left:0}.filters :deep(.el-card__body){grid-template-columns:1fr}.filters :deep(.el-form),.filters :deep(.el-form-item),.filters :deep(.el-select),.filters :deep(.el-button){width:100%!important}.line-heading{align-items:flex-start;flex-direction:column}.line-heading>div:first-child{align-items:flex-start;flex-wrap:wrap}.source-panel{grid-template-columns:1fr}.inline-fields{grid-template-columns:1fr}}
</style>
