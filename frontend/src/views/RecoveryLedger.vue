<template>
  <div class="recovery-ledger">
    <section class="hero">
      <div><div class="eyebrow">RECOVERY & SUB-METER LEDGER</div><h1>用户抄表、应收与回款</h1><p>供电结算总表、用户内部抄表、月度应收和实际回款分别登记；一笔应收可以连续追加多笔回款。</p></div>
      <div class="hero-actions">
        <el-button @click="downloadRecoveryTemplate">下载 Excel 模板</el-button>
        <el-button type="success" @click="openImport">批量导入</el-button>
        <el-button @click="openCustomer">新增用户</el-button>
        <el-button @click="openInternalMeter">登记内部表</el-button>
        <el-button type="primary" @click="openReading">录入抄表</el-button>
        <el-button type="warning" @click="openReceivable">登记应收</el-button>
      </div>
    </section>

    <el-card shadow="never" class="filters">
      <el-form :inline="true">
        <el-form-item label="试点小区"><el-select v-model="communityId" style="width:210px" @change="changeCommunity"><el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" /></el-select></el-form-item>
        <el-form-item label="账期"><el-date-picker v-model="recordMonth" type="month" value-format="YYYY-MM-01" /></el-form-item>
        <el-form-item><el-button type="primary" :loading="loading" @click="loadOverview">刷新对账</el-button></el-form-item>
      </el-form>
      <span>所选账期：{{ data.record_month || '-' }}</span>
    </el-card>

    <template v-if="data.totals">
      <div class="kpi-grid">
        <div class="kpi"><span>供电总表电量</span><strong>{{ number(data.totals.supply_consumption_kwh) }}</strong><small>kWh（每块结算表只计一次）</small></div>
        <div class="kpi"><span>用户内部表电量</span><strong>{{ number(data.totals.internal_consumption_kwh) }}</strong><small>kWh</small></div>
        <div class="kpi gap"><span>待解释电量差额</span><strong>{{ number(data.totals.unexplained_gap_kwh) }}</strong><small>总表 - 用户分表，不直接定性</small></div>
        <div class="kpi"><span>月度应收 / 实收</span><strong>¥ {{ money(data.totals.receivable_amount) }}</strong><small>实收 ¥ {{ money(data.totals.received_amount) }}</small></div>
        <div class="kpi outstanding"><span>未回款</span><strong>¥ {{ money(data.totals.outstanding_amount) }}</strong><small>按所选账期应收累计</small></div>
        <div class="kpi burden"><span>物业净负担</span><strong>¥ {{ money(data.totals.property_net_burden) }}</strong><small>供电成本 - 该账期累计实收</small></div>
      </div>

      <el-card v-for="group in data.settlement_meters" :key="group.settlement_meter_id" shadow="never" class="panel">
        <template #header>
          <div class="panel-heading"><div><strong>结算表 {{ group.settlement_meter_no }}</strong><span>{{ group.customers.length }} 个用户共用该供电结算边界</span></div><el-tag :type="group.supply_quality_status === 'valid' ? 'success' : 'warning'">供电事实 {{ group.supply_quality_status }}</el-tag></div>
        </template>
        <div class="settlement-summary">
          <div><span>总表电量</span><strong>{{ number(group.supply_consumption_kwh) }} kWh</strong></div>
          <div><span>分表合计</span><strong>{{ number(group.internal_consumption_kwh) }} kWh</strong></div>
          <div><span>待解释差额</span><strong>{{ number(group.unexplained_gap_kwh) }} kWh</strong><small>{{ group.unexplained_gap_pct === null ? '总表为0/缺失' : `${group.unexplained_gap_pct}%` }}</small></div>
          <div><span>供电成本</span><strong>¥ {{ money(group.supply_cost) }}</strong></div>
        </div>
        <el-table :data="group.customers" border stripe row-key="id">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="customer-detail">
                <section><h4>内部抄表</h4><el-table :data="row.readings" size="small" border><el-table-column prop="meter_no" label="内部表" /><el-table-column prop="previous_reading" label="上期示数" /><el-table-column prop="current_reading" label="本期示数" /><el-table-column prop="consumption" label="电量(kWh)" /><el-table-column prop="quality_status" label="质量"><template #default="{ row: reading }"><el-tag :type="reading.quality_status === 'valid' ? 'success' : 'warning'">{{ reading.quality_status }}</el-tag></template></el-table-column></el-table></section>
                <section>
                  <h4>回款明细</h4>
                  <el-table :data="row.receivable?.payments || []" size="small" border>
                    <el-table-column prop="payment_date" label="日期" width="104" />
                    <el-table-column prop="amount" label="金额" width="108" align="right">
                      <template #default="{ row: payment }"><span :class="payment.status === 'reversed' ? 'reversed-payment' : ''">¥ {{ money(payment.amount) }}</span></template>
                    </el-table-column>
                    <el-table-column prop="reference" label="流水/单据" min-width="130"><template #default="{ row: payment }">{{ payment.reference || '-' }}</template></el-table-column>
                    <el-table-column label="状态" width="82"><template #default="{ row: payment }"><el-tag :type="payment.status === 'reversed' ? 'info' : 'success'">{{ payment.status === 'reversed' ? '已冲销' : '有效' }}</el-tag></template></el-table-column>
                    <el-table-column label="来源" width="82"><template #default="{ row: payment }">{{ payment.source_batch_id ? '批量导入' : '手工' }}</template></el-table-column>
                    <el-table-column label="操作" width="72" fixed="right"><template #default="{ row: payment }"><el-button link type="danger" :disabled="payment.status === 'reversed'" @click="openReversal(payment)">冲销</el-button></template></el-table-column>
                  </el-table>
                  <el-empty v-if="!row.receivable?.payments?.length" description="尚无回款" :image-size="42" />
                </section>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="customer_code" label="用户编码" width="110" />
          <el-table-column prop="customer_name" label="用户" min-width="130" />
          <el-table-column label="内部表" width="95"><template #default="{ row }">{{ row.internal_meters.length }} 块</template></el-table-column>
          <el-table-column label="分表电量" width="120" align="right"><template #default="{ row }">{{ number(row.internal_consumption_kwh) }}</template></el-table-column>
          <el-table-column label="应收" width="110" align="right"><template #default="{ row }">¥ {{ money(row.receivable?.receivable_amount) }}</template></el-table-column>
          <el-table-column label="实收" width="110" align="right"><template #default="{ row }">¥ {{ money(row.receivable?.received_amount) }}</template></el-table-column>
          <el-table-column label="未回款" width="110" align="right"><template #default="{ row }"><span :class="row.receivable?.outstanding_amount > 0 ? 'warning-text' : ''">¥ {{ money(row.receivable?.outstanding_amount) }}</span></template></el-table-column>
          <el-table-column label="状态" width="105"><template #default="{ row }"><el-tag :type="row.receivable?.recovery_status === '已收' ? 'success' : row.receivable ? 'warning' : 'info'">{{ row.receivable?.recovery_status || '未登记应收' }}</el-tag></template></el-table-column>
          <el-table-column label="操作" width="105" fixed="right"><template #default="{ row }"><el-button link type="primary" :disabled="!row.receivable || row.receivable.outstanding_amount <= 0" @click="openPayment(row.receivable)">追加回款</el-button></template></el-table-column>
        </el-table>
      </el-card>

      <el-alert :title="data.boundary" type="info" :closable="false" show-icon class="boundary" />
    </template>

    <el-empty v-if="!loading && !data.settlement_meters?.length" description="尚无代收代付用户。先建立用户并关联供电结算表。"><el-button type="primary" @click="openCustomer">新增用户</el-button></el-empty>

    <el-dialog v-model="customerDialog" title="新增代收代付用户" width="600px">
      <el-form :model="customerForm" label-width="110px">
        <el-form-item label="供电结算表"><el-select v-model="customerForm.settlement_meter_id" filterable style="width:100%"><el-option v-for="meter in meters" :key="meter.id" :label="meter.meter_no" :value="meter.id" /></el-select></el-form-item>
        <el-form-item label="用户编码"><el-input v-model="customerForm.customer_code" /></el-form-item>
        <el-form-item label="用户名称"><el-input v-model="customerForm.customer_name" /></el-form-item>
        <el-form-item label="用户类型"><el-input v-model="customerForm.customer_type" placeholder="商户、单位、其他" /></el-form-item>
        <el-form-item label="计费说明"><el-input v-model="customerForm.billing_notes" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="customerDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveCustomer">保存用户</el-button></template>
    </el-dialog>

    <el-dialog v-model="meterDialog" title="登记用户内部电表" width="580px">
      <el-form :model="meterForm" label-width="110px">
        <el-form-item label="用户"><el-select v-model="meterForm.customer_id" filterable style="width:100%"><el-option v-for="item in customers" :key="item.id" :label="`${item.customer_code} · ${item.customer_name}`" :value="item.id" /></el-select></el-form-item>
        <el-form-item label="内部表编号"><el-input v-model="meterForm.meter_no" /></el-form-item>
        <el-form-item label="安装位置"><el-input v-model="meterForm.location" /></el-form-item>
        <el-form-item label="倍率"><el-input-number v-model="meterForm.multiplier" :min="0.000001" :precision="3" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="meterDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveInternalMeter">保存内部表</el-button></template>
    </el-dialog>

    <el-dialog v-model="readingDialog" title="录入月度抄表" width="640px">
      <el-form :model="readingForm" label-width="110px">
        <el-form-item label="用户内部表"><el-select v-model="readingForm.customer_meter_id" filterable style="width:100%"><el-option v-for="item in internalMeters" :key="item.id" :label="`${item.customer_name} · ${item.meter_no}`" :value="item.id" /></el-select></el-form-item>
        <el-form-item label="账期"><el-date-picker v-model="readingForm.record_month" type="month" value-format="YYYY-MM-01" style="width:100%" /></el-form-item>
        <el-form-item label="抄表日期"><el-date-picker v-model="readingForm.reading_date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="上期/本期示数"><div class="inline-fields"><el-input-number v-model="readingForm.previous_reading" :precision="2" /><el-input-number v-model="readingForm.current_reading" :precision="2" /></div></el-form-item>
        <el-alert title="系统按（本期示数 - 上期示数）× 倍率计算电量；如换表请分段核实后再登记。" type="info" :closable="false" />
      </el-form>
      <template #footer><el-button @click="readingDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveReading">保存抄表</el-button></template>
    </el-dialog>

    <el-dialog v-model="receivableDialog" title="登记月度应收" width="620px">
      <el-form :model="receivableForm" label-width="110px">
        <el-form-item label="用户"><el-select v-model="receivableForm.customer_id" filterable style="width:100%"><el-option v-for="item in customers" :key="item.id" :label="`${item.customer_code} · ${item.customer_name}`" :value="item.id" /></el-select></el-form-item>
        <el-form-item label="账期"><el-date-picker v-model="receivableForm.record_month" type="month" value-format="YYYY-MM-01" style="width:100%" /></el-form-item>
        <el-form-item label="计费单价"><el-input-number v-model="receivableForm.unit_price" :min="0" :precision="4" /><span class="unit">元/kWh</span></el-form-item>
        <el-form-item label="应收金额"><el-input-number v-model="receivableForm.amount" :min="0" :precision="2" placeholder="留空则按抄表电量×单价" /></el-form-item>
        <el-form-item label="到期日"><el-date-picker v-model="receivableForm.due_date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="单据编号"><el-input v-model="receivableForm.reference" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="receivableDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="saveReceivable">保存应收</el-button></template>
    </el-dialog>

    <el-dialog v-model="paymentDialog" title="追加实际回款" width="580px">
      <el-alert :title="`本笔应收尚未回款 ¥ ${money(selectedReceivable?.outstanding_amount)}`" type="warning" :closable="false" style="margin-bottom:14px" />
      <el-form :model="paymentForm" label-width="105px">
        <el-form-item label="回款日期"><el-date-picker v-model="paymentForm.payment_date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="回款金额"><el-input-number v-model="paymentForm.amount" :min="0.01" :max="selectedReceivable?.outstanding_amount || undefined" :precision="2" /></el-form-item>
        <el-form-item label="流水/单据"><el-input v-model="paymentForm.reference" /></el-form-item>
        <el-form-item label="回款方式"><el-input v-model="paymentForm.payment_method" placeholder="转账、现金等" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="paymentForm.notes" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="paymentDialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="savePayment">保存本次回款</el-button></template>
    </el-dialog>

    <el-dialog v-model="reversalDialog" title="冲销回款（保留原记录）" width="600px">
      <el-alert
        :title="`原回款 ¥ ${money(selectedPayment?.amount)} · ${selectedPayment?.reference || '无流水号'}`"
        description="冲销不会删除或改写原回款；该笔金额将退出实收汇总，审计记录会保留操作人、时间和原因。"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom:16px"
      />
      <el-form :model="reversalForm" label-width="105px">
        <el-form-item label="冲销原因" required><el-input v-model="reversalForm.reason" type="textarea" :rows="3" placeholder="例如：银行退回、重复登记、金额录入错误" /></el-form-item>
        <el-form-item label="冲销单号"><el-input v-model="reversalForm.reference" placeholder="可选：退款流水或内部更正单号" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="reversalDialog=false">取消</el-button><el-button type="danger" :loading="saving" @click="saveReversal">确认冲销</el-button></template>
    </el-dialog>

    <el-dialog v-model="importDialog" title="用户月度抄表、应收与回款批量导入" width="min(1160px, 96vw)" destroy-on-close>
      <el-steps :active="importStep" finish-status="success" class="import-steps">
        <el-step title="选择与映射" />
        <el-step title="逐行预览" />
        <el-step title="确认完成" />
      </el-steps>

      <div v-if="importStep === 0" class="import-stage">
        <el-alert
          title="先预览，后整批确认"
          type="info"
          :closable="false"
          show-icon
        >
          <p>标准模板支持同一用户同一账期多块内部表和多笔回款；重复行的应收字段必须保持一致。</p>
          <p>也可上传供电公司导出后自行整理的 Excel/CSV。系统无法识别列名时，会在下方要求人工映射；预览不会写入账本。</p>
        </el-alert>

        <div class="upload-row">
          <el-upload
            ref="importUploadRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleImportFile"
            :on-remove="clearImportFile"
            accept=".xlsx,.xls,.csv"
          >
            <el-button type="primary">选择 Excel / CSV</el-button>
            <template #tip><div class="el-upload__tip">文件仅用于本次预览；服务端解析后立即清理暂存文件。</div></template>
          </el-upload>
          <el-form label-width="95px" class="community-fallback">
            <el-form-item label="缺省小区">
              <el-input v-model="importForm.community_name" placeholder="文件无小区列时使用" />
            </el-form-item>
          </el-form>
        </div>

        <el-card v-if="mappingState.required" shadow="never" class="mapping-card">
          <template #header><div class="mapping-heading"><strong>确认自定义表格字段</strong><span>带 * 为基础必需字段；应收金额或计费单价至少映射一项。</span></div></template>
          <el-row :gutter="12">
            <el-col v-for="field in recoveryMappingFields" :key="field.key" :xs="24" :sm="12" :lg="8">
              <el-form-item :label="field.label" :required="field.required" label-width="120px">
                <el-select v-model="mappingState.fields[field.key]" clearable filterable placeholder="选择原表列" style="width:100%">
                  <el-option v-for="column in mappingState.columns" :key="column" :label="column" :value="column" />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>
        </el-card>
      </div>

      <div v-else-if="importStep === 1" class="import-stage">
        <el-alert
          :title="previewData.invalid ? `发现 ${previewData.invalid} 行问题，整批暂不能确认` : `共 ${previewData.total} 行全部通过，可确认写入`"
          :type="previewData.invalid ? 'warning' : 'success'"
          :closable="false"
          show-icon
        />
        <div class="preview-kpis">
          <div><span>用户账期</span><strong>{{ previewData.customer_month_groups || 0 }}</strong></div>
          <div><span>拟新建用户</span><strong>{{ previewData.planned_new_customers || 0 }}</strong></div>
          <div><span>拟新建内部表</span><strong>{{ previewData.planned_new_internal_meters || 0 }}</strong></div>
          <div><span>拟写入抄表</span><strong>{{ previewData.planned_readings || 0 }}</strong></div>
          <div><span>拟写入回款</span><strong>{{ previewData.planned_payments || 0 }}</strong></div>
          <div><span>源文件校验</span><strong class="hash" :title="previewData.file_sha256">{{ shortHash(previewData.file_sha256) }}</strong></div>
        </div>
        <el-table :data="previewData.records || []" border stripe max-height="430" row-key="row_num">
          <el-table-column prop="row_num" label="行" width="58" align="center" />
          <el-table-column prop="community_name" label="小区" min-width="110" />
          <el-table-column prop="settlement_meter_no" label="供电结算表" min-width="130" />
          <el-table-column label="用户" min-width="155"><template #default="{ row }"><strong>{{ row.customer_code }}</strong><br><span class="muted">{{ row.customer_name }}</span></template></el-table-column>
          <el-table-column prop="internal_meter_no" label="内部表" min-width="115"><template #default="{ row }">{{ row.internal_meter_no || '-' }}</template></el-table-column>
          <el-table-column prop="record_month" label="账期" width="108" />
          <el-table-column label="应收" width="100" align="right"><template #default="{ row }">¥ {{ money(row.group_receivable_amount) }}</template></el-table-column>
          <el-table-column label="本次回款" width="105" align="right"><template #default="{ row }">¥ {{ money(row.payment_amount) }}</template></el-table-column>
          <el-table-column label="动作" width="115"><template #default="{ row }"><span>{{ actionLabel(row.customer_action, '用户') }}</span><br><span class="muted">{{ actionLabel(row.internal_meter_action, '内部表') }}</span></template></el-table-column>
          <el-table-column label="校验" width="78"><template #default="{ row }"><el-tag :type="row.valid ? (row.warnings?.length ? 'warning' : 'success') : 'danger'">{{ row.valid ? (row.warnings?.length ? '有提示' : '通过') : '错误' }}</el-tag></template></el-table-column>
          <el-table-column label="问题与提示" min-width="250">
            <template #default="{ row }">
              <div v-for="message in row.errors || []" :key="`e-${message}`" class="error-text">{{ message }}</div>
              <div v-for="message in row.warnings || []" :key="`w-${message}`" class="warning-note">{{ message }}</div>
              <span v-if="!row.errors?.length && !row.warnings?.length" class="ok-text">字段与台账校验通过</span>
            </template>
          </el-table-column>
        </el-table>
        <p class="import-boundary">确认采用整批事务：任一行无效或确认时主数据发生冲突，整批不写入；既有账期不会被静默覆盖。</p>
      </div>

      <div v-else class="import-stage">
        <el-result icon="success" title="批量导入完成" :sub-title="importResult.message || '规范化账本已经刷新'">
          <template #extra>
            <div class="result-grid">
              <span>用户 {{ importResult.results?.customers_created || 0 }}</span>
              <span>内部表 {{ importResult.results?.internal_meters_created || 0 }}</span>
              <span>抄表 {{ importResult.results?.readings_created || 0 }}</span>
              <span>应收 {{ importResult.results?.receivables_created || 0 }}</span>
              <span>回款 {{ importResult.results?.payments_created || 0 }}</span>
            </div>
          </template>
        </el-result>
      </div>

      <template #footer>
        <el-button v-if="importStep === 0" @click="importDialog=false">取消</el-button>
        <el-button v-if="importStep === 0" @click="downloadRecoveryTemplate">下载标准模板</el-button>
        <el-button v-if="importStep === 0" type="primary" :loading="importLoading" @click="previewRecoveryImport">预览数据</el-button>
        <el-button v-if="importStep === 1" @click="importStep=0">返回修改</el-button>
        <el-button v-if="importStep === 1" type="primary" :disabled="previewData.invalid > 0" :loading="importLoading" @click="confirmRecoveryImport">确认整批导入</el-button>
        <el-button v-if="importStep === 2" type="primary" @click="importDialog=false">完成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi, recoveryLedgerApi } from '@/api'
import { downloadXlsx } from '@/utils/download'

const route = useRoute()
const today = new Date().toISOString().slice(0,10)
const currentMonth = today.slice(0,7) + '-01'
const loading=ref(false), saving=ref(false), communities=ref([]), meters=ref([]), customers=ref([]), communityId=ref(null), recordMonth=ref(currentMonth), data=ref({})
const customerDialog=ref(false), meterDialog=ref(false), readingDialog=ref(false), receivableDialog=ref(false), paymentDialog=ref(false), reversalDialog=ref(false), importDialog=ref(false), selectedReceivable=ref(null), selectedPayment=ref(null)
const customerForm=ref({settlement_meter_id:null,customer_code:'',customer_name:'',customer_type:'商户',billing_notes:''})
const meterForm=ref({customer_id:null,meter_no:'',location:'',multiplier:1})
const readingForm=ref({customer_meter_id:null,record_month:currentMonth,reading_date:today,previous_reading:0,current_reading:0})
const receivableForm=ref({customer_id:null,record_month:currentMonth,unit_price:null,amount:null,due_date:'',reference:''})
const paymentForm=ref({payment_date:today,amount:null,reference:'',payment_method:'转账',notes:''})
const reversalForm=ref({reason:'',reference:''})
const internalMeters=computed(() => customers.value.flatMap(customer => (customer.internal_meters||[]).map(meter => ({...meter,customer_name:customer.customer_name}))))
const selectedCommunity=computed(() => communities.value.find(item => item.id === communityId.value))

const importStep=ref(0), importLoading=ref(false), importUploadRef=ref(null), importFile=ref(null)
const importForm=ref({community_name:''})
const mappingState=ref({required:false,columns:[],fields:{},selectedSheet:''})
const previewData=ref({total:0,valid:0,invalid:0,records:[],batch_id:''})
const importResult=ref({message:'',results:{}})
const recoveryMappingFields=[
  {key:'community_name',label:'小区名称',required:false},
  {key:'settlement_meter_no',label:'供电结算表',required:true},
  {key:'customer_code',label:'用户编码',required:true},
  {key:'customer_name',label:'用户名称',required:true},
  {key:'customer_type',label:'用户类型',required:false},
  {key:'internal_meter_no',label:'内部表编号',required:false},
  {key:'internal_meter_location',label:'内部表位置',required:false},
  {key:'record_month',label:'费用月份',required:true},
  {key:'reading_date',label:'抄表日期',required:false},
  {key:'previous_reading',label:'上期示数',required:false},
  {key:'current_reading',label:'本期示数',required:false},
  {key:'multiplier',label:'倍率',required:false},
  {key:'reading_consumption',label:'分表电量',required:false},
  {key:'billing_consumption',label:'计费电量',required:false},
  {key:'unit_price',label:'计费单价',required:false},
  {key:'receivable_amount',label:'应收金额',required:false},
  {key:'due_date',label:'应收截止日',required:false},
  {key:'receivable_reference',label:'应收单号',required:false},
  {key:'payment_date',label:'回款日期',required:false},
  {key:'payment_amount',label:'本次回款',required:false},
  {key:'payment_reference',label:'回款流水',required:false},
  {key:'payment_method',label:'回款方式',required:false},
  {key:'notes',label:'备注',required:false}
]

const loadReference=async()=>{ if(!communityId.value)return; const [customerResult,meterResult]=await Promise.all([recoveryLedgerApi.customers({community_id:communityId.value}),meterApi.options({community_id:communityId.value})]); customers.value=customerResult.data?.customers||[]; meters.value=meterResult.data||[] }
const loadOverview=async()=>{ if(!communityId.value)return; loading.value=true; try{ const result=await recoveryLedgerApi.overview({community_id:communityId.value,record_month:recordMonth.value||undefined}); data.value=result.data||{}; if(!recordMonth.value&&data.value.record_month)recordMonth.value=data.value.record_month }finally{loading.value=false} }
const changeCommunity=async()=>{ await loadReference(); await loadOverview() }
const openCustomer=()=>{customerForm.value={settlement_meter_id:meters.value[0]?.id||null,customer_code:'',customer_name:'',customer_type:'商户',billing_notes:''};customerDialog.value=true}
const openInternalMeter=()=>{meterForm.value={customer_id:customers.value[0]?.id||null,meter_no:'',location:'',multiplier:1};meterDialog.value=true}
const openReading=()=>{readingForm.value={customer_meter_id:internalMeters.value[0]?.id||null,record_month:recordMonth.value||currentMonth,reading_date:today,previous_reading:0,current_reading:0};readingDialog.value=true}
const openReceivable=()=>{receivableForm.value={customer_id:customers.value[0]?.id||null,record_month:recordMonth.value||currentMonth,unit_price:null,amount:null,due_date:'',reference:''};receivableDialog.value=true}
const openPayment=(receivable)=>{selectedReceivable.value=receivable;paymentForm.value={payment_date:today,amount:receivable.outstanding_amount,reference:'',payment_method:'转账',notes:''};paymentDialog.value=true}
const openReversal=(payment)=>{selectedPayment.value=payment;reversalForm.value={reason:'',reference:''};reversalDialog.value=true}
const openImport=()=>{
  importStep.value=0
  importFile.value=null
  importForm.value={community_name:selectedCommunity.value?.name||''}
  mappingState.value={required:false,columns:[],fields:{},selectedSheet:''}
  previewData.value={total:0,valid:0,invalid:0,records:[],batch_id:''}
  importResult.value={message:'',results:{}}
  importUploadRef.value?.clearFiles()
  importDialog.value=true
}
const perform=async(callback,dialog,reloadReference=false)=>{saving.value=true;try{const result=await callback();if(result.success){ElMessage.success('已保存');dialog.value=false;if(reloadReference)await loadReference();await loadOverview()}}finally{saving.value=false}}
const saveCustomer=()=>perform(()=>recoveryLedgerApi.createCustomer({...customerForm.value,community_id:communityId.value}),customerDialog,true)
const saveInternalMeter=()=>perform(()=>recoveryLedgerApi.addCustomerMeter(meterForm.value.customer_id,meterForm.value),meterDialog,true)
const saveReading=()=>perform(()=>recoveryLedgerApi.addReading(readingForm.value),readingDialog,false)
const saveReceivable=()=>perform(()=>recoveryLedgerApi.addReceivable({...receivableForm.value,amount:receivableForm.value.amount ?? undefined,due_date:receivableForm.value.due_date||undefined}),receivableDialog,false)
const savePayment=()=>perform(()=>recoveryLedgerApi.addPayment(selectedReceivable.value.id,paymentForm.value),paymentDialog,false)
const saveReversal=async()=>{
  if(!reversalForm.value.reason.trim()){ElMessage.warning('请填写冲销原因');return}
  saving.value=true
  try{
    const result=await recoveryLedgerApi.reversePayment(selectedPayment.value.id,{reason:reversalForm.value.reason.trim(),reference:reversalForm.value.reference.trim()||undefined})
    if(result.success){ElMessage.success('回款已冲销，原记录仍保留');reversalDialog.value=false;await loadOverview()}
    else ElMessage.error(result.message||'回款冲销失败')
  }finally{saving.value=false}
}

const downloadRecoveryTemplate=async()=>{
  try{
    const response=await recoveryLedgerApi.downloadTemplate()
    await downloadXlsx(response,'用户月度抄表与回款导入模板.xlsx')
    ElMessage.success('已开始下载 Excel 模板，请在浏览器下载列表中打开')
  }catch(error){ElMessage.error(error.message||'模板下载失败，请检查权限或服务状态')}
}
const handleImportFile=(file)=>{
  importFile.value=file.raw
  mappingState.value={required:false,columns:[],fields:{},selectedSheet:''}
}
const clearImportFile=()=>{importFile.value=null}
const previewRecoveryImport=async()=>{
  if(!importFile.value){ElMessage.warning('请先选择 Excel 或 CSV 文件');return}
  importLoading.value=true
  try{
    const formData=new FormData()
    formData.append('file',importFile.value)
    if(importForm.value.community_name.trim())formData.append('community_name',importForm.value.community_name.trim())
    if(mappingState.value.required){
      formData.append('mapping',JSON.stringify(mappingState.value.fields))
      if(mappingState.value.selectedSheet)formData.append('sheet_name',mappingState.value.selectedSheet)
    }
    const result=await recoveryLedgerApi.previewImport(formData)
    if(result.success){
      previewData.value=result.data
      mappingState.value.required=false
      importStep.value=1
      result.data.invalid?ElMessage.warning('预览完成，请先修正无效行'):ElMessage.success('全部行校验通过，可确认导入')
    }else if(result.mapping_required){
      mappingState.value={
        required:true,
        columns:result.data?.columns||[],
        fields:{...(result.data?.suggested_mapping||{})},
        selectedSheet:result.data?.selected_sheet||''
      }
      ElMessage.warning('请确认自定义列与系统字段的对应关系')
    }else ElMessage.error(result.message||'文件预览失败')
  }catch(error){ElMessage.error('文件处理失败，请检查格式后重试')}
  finally{importLoading.value=false}
}
const confirmRecoveryImport=async()=>{
  if(!previewData.value.batch_id){ElMessage.error('导入批次已失效，请重新预览');return}
  if(previewData.value.invalid>0){ElMessage.warning('存在无效行，整批不能确认');return}
  importLoading.value=true
  try{
    const result=await recoveryLedgerApi.confirmImport({batch_id:previewData.value.batch_id})
    if(!result.success){ElMessage.error(result.message||'确认导入失败');return}
    importResult.value={message:result.message,results:result.results||{}}
    importStep.value=2
    await loadReference()
    await loadOverview()
    ElMessage.success('规范化台账已整批写入')
  }catch(error){ElMessage.error('确认导入失败，数据库未写入')}
  finally{importLoading.value=false}
}
const actionLabel=(action,noun)=>({create:`新建${noun}`,reuse:`复用${noun}`,none:`无${noun}`}[action]||'-')
const shortHash=(value)=>value?`${value.slice(0,8)}…${value.slice(-6)}`:'-'
const money=(value)=>Number(value||0).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2})
const number=(value)=>Number(value||0).toLocaleString('zh-CN',{maximumFractionDigits:2})

onMounted(async()=>{
  const result=await communityApi.list({page_size:200})
  communities.value=result.data||[]
  const requestedCommunity=Number(route.query.community_id)
  communityId.value=communities.value.some(item=>item.id===requestedCommunity)?requestedCommunity:(communities.value[0]?.id||null)
  if(typeof route.query.record_month==='string')recordMonth.value=route.query.record_month
  await changeCommunity()
  if(route.query.open_import==='recovery')openImport()
})
</script>

<style scoped>
.recovery-ledger{color:#142b36}.hero{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;padding:24px 28px;color:#fff;background:linear-gradient(120deg,#102733,#173d4a 70%,#1b6268);border-left:6px solid #d99225}.eyebrow{color:#f3b65e;font-size:11px;font-weight:700;letter-spacing:.17em}.hero h1{margin:6px 0 8px;font-size:28px}.hero p{max-width:760px;color:#c9d6dc;line-height:1.7}.hero-actions{display:flex;flex-wrap:wrap;justify-content:flex-end}.filters{margin-top:14px;border-radius:0}.filters :deep(.el-card__body){display:flex;justify-content:space-between;align-items:center;padding-bottom:4px}.filters span{color:#687b86;font:12px Consolas,monospace}.kpi-grid{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:14px 0}.kpi{padding:15px;background:#fff;border-top:4px solid #2b747a;box-shadow:0 1px 4px rgba(15,40,50,.08)}.kpi.gap,.kpi.outstanding{border-color:#d99225}.kpi.burden{border-color:#b44d3e}.kpi span,.kpi small{display:block;color:#72818a;font-size:11px}.kpi strong{display:block;margin:7px 0 4px;font:700 18px Consolas,monospace}.panel{margin-top:14px;border-radius:0}.panel-heading{display:flex;justify-content:space-between;align-items:center}.panel-heading div span{margin-left:12px;color:#6d7d87;font-size:13px}.settlement-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;margin-bottom:12px;background:#dce5e8}.settlement-summary div{padding:12px;background:#f7fafb}.settlement-summary span,.settlement-summary small{display:block;color:#71818a;font-size:12px}.settlement-summary strong{display:block;margin:5px 0;font:700 16px Consolas,monospace}.customer-detail{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding:12px 28px;background:#f6f9fa}.customer-detail h4{margin-bottom:8px}.warning-text{color:#b35e0d;font-weight:700}.boundary{margin-top:14px}.inline-fields{display:grid;width:100%;grid-template-columns:1fr 1fr;gap:10px}.unit{margin-left:8px;color:#71818a}
@media(max-width:1250px){.kpi-grid{grid-template-columns:repeat(3,1fr)}.hero{align-items:flex-start;flex-direction:column}.customer-detail{grid-template-columns:1fr}}
@media(max-width:700px){.hero{padding:18px 16px}.hero h1{font-size:23px}.hero-actions{display:grid;width:100%;grid-template-columns:1fr}.hero-actions :deep(.el-button){width:100%;margin-left:0}.filters :deep(.el-card__body){align-items:flex-start;flex-direction:column}.filters :deep(.el-form),.filters :deep(.el-form-item),.filters :deep(.el-select),.filters :deep(.el-date-editor),.filters :deep(.el-button){width:100%!important}.kpi-grid,.settlement-summary{grid-template-columns:1fr}.panel-heading{align-items:flex-start;flex-direction:column;gap:6px}.panel-heading div span{display:block;margin:4px 0 0}.inline-fields{grid-template-columns:1fr}}
.reversed-payment{color:#89959b;text-decoration:line-through}
.import-steps{margin:0 0 22px}.import-stage{min-height:270px}.import-stage :deep(.el-alert__content p){margin:4px 0;line-height:1.55}
.upload-row{display:grid;grid-template-columns:minmax(300px,1fr) minmax(320px,1fr);gap:28px;align-items:start;margin:22px 4px}.community-fallback{margin-top:1px}
.mapping-card{border-color:#d99225}.mapping-heading{display:flex;justify-content:space-between;gap:18px}.mapping-heading span,.muted{color:#75858d;font-size:12px}
.preview-kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin:14px 0}.preview-kpis div{padding:10px;background:#f3f7f8;border-left:3px solid #2b747a}.preview-kpis span{display:block;color:#71818a;font-size:11px}.preview-kpis strong{display:block;margin-top:4px;font:700 16px Consolas,monospace}.preview-kpis .hash{font-size:11px;overflow:hidden;text-overflow:ellipsis}
.error-text{color:#b42318;line-height:1.5}.warning-note{color:#a35e05;line-height:1.5}.ok-text{color:#31735b}.import-boundary{margin:12px 0 0;color:#697a83;font-size:12px}
.result-grid{display:flex;flex-wrap:wrap;justify-content:center;gap:8px}.result-grid span{padding:7px 12px;color:#31525c;background:#eef4f5;border-radius:2px;font:12px Consolas,monospace}
@media(max-width:980px){.preview-kpis{grid-template-columns:repeat(3,1fr)}.upload-row{grid-template-columns:1fr}}
@media(max-width:700px){.preview-kpis{grid-template-columns:1fr}.mapping-heading{align-items:flex-start;flex-direction:column;gap:6px}}
</style>
