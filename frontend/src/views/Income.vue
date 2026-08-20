<template>
  <div class="income-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>电费代收代付管理</span>
          <div>
            <el-button @click="downloadTemplate">
              <el-icon><Download /></el-icon>
              下载 Excel 模板
            </el-button>
            <el-button type="warning" @click="showImportDialog">
              <el-icon><Upload /></el-icon>
              表格导入
            </el-button>
            <el-button type="primary" @click="showAddDialog">
              <el-icon><Plus /></el-icon>
              添加回款记录
            </el-button>
          </div>
        </div>
      </template>

      <!-- 筛选条件 -->
      <el-form :inline="true" :model="filterForm" style="margin-bottom: 20px">
        <el-form-item label="小区">
          <el-select v-model="filterForm.community_id" placeholder="选择小区" clearable @change="loadData" style="width: 200px">
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="收入类型">
          <el-select v-model="filterForm.income_type" placeholder="选择类型" clearable @change="loadData" style="width: 180px">
            <el-option
              v-for="type in incomeTypes.default_types"
              :key="type.value"
              :label="type.label"
              :value="type.value"
            >
              <span>{{ type.icon }} {{ type.label }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="dateRange"
            type="monthrange"
            range-separator="至"
            start-placeholder="开始月份"
            end-placeholder="结束月份"
            format="YYYY-MM"
            value-format="YYYY-MM-DD"
            @change="loadData"
          />
        </el-form-item>
      </el-form>

      <el-table :data="incomes" stripe v-loading="loading">
        <el-table-column prop="record_date" label="记录日期" width="120" />
        <el-table-column prop="community_name" label="所属小区" width="120" />
        <el-table-column prop="income_type" label="收入类型" width="150">
          <template #default="{ row }">
            {{ getTypeIcon(row.income_type) }} {{ row.income_type }}
          </template>
        </el-table-column>
        <el-table-column prop="customer_name" label="客户名称" width="150" />
        <el-table-column prop="consumption" label="用电量(kWh)" width="120" align="right">
          <template #default="{ row }">
            {{ row.consumption ? row.consumption.toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="receivable_amount" label="应收(元)" width="110" align="right">
          <template #default="{ row }">
            {{ Number(row.receivable_amount || 0).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="received_amount" label="实收(元)" width="110" align="right">
          <template #default="{ row }">
            <el-tag type="success">{{ Number(row.received_amount || 0).toFixed(2) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="outstanding_amount" label="未收(元)" width="110" align="right">
          <template #default="{ row }">
            <span :style="{ color: row.outstanding_amount > 0 ? '#d97706' : '#64748b' }">
              {{ Number(row.outstanding_amount || 0).toFixed(2) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="recovery_status" label="回款状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.recovery_status === '已收' ? 'success' : row.recovery_status === '未收' ? 'danger' : 'warning'">
              {{ row.recovery_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" show-overflow-tooltip />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="showEditDialog(row)">编辑</el-button>
            <el-popconfirm title="确定删除吗？" @confirm="handleDelete(row.id)">
              <template #reference>
                <el-button size="small" type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页组件 -->
      <div style="margin-top: 20px; display: flex; justify-content: space-between; align-items: center">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>

      <!-- 统计汇总 -->
      <div style="margin-top: 20px; padding: 15px; background: #f5f7fa; border-radius: 4px">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-statistic title="总记录数" :value="pagination.total" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="当前页应收(元)" :value="totalReceivable" :precision="2" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="当前页实收(元)" :value="totalReceived" :precision="2" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="当前页未收(元)" :value="totalOutstanding" :precision="2" />
          </el-col>
        </el-row>
      </div>
    </el-card>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <el-form :model="formData" :rules="rules" ref="formRef" label-width="110px">
        <el-form-item label="所属小区" prop="community_id">
          <el-select v-model="formData.community_id" placeholder="请选择小区" style="width: 100%">
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="记录日期" prop="record_date">
          <el-date-picker
            v-model="formData.record_date"
            type="month"
            placeholder="选择月份"
            format="YYYY-MM"
            value-format="YYYY-MM-01"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="收入类型" prop="income_type">
          <el-select v-model="formData.income_type" placeholder="请选择类型" style="width: 100%">
            <el-option
              v-for="type in incomeTypes.default_types"
              :key="type.value"
              :label="type.label"
              :value="type.value"
            >
              <span>{{ type.icon }} {{ type.label }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="客户名称">
          <el-input v-model="formData.customer_name" placeholder="如：5号商铺、张三" />
        </el-form-item>
        <el-form-item label="关联电表">
          <el-select v-model="formData.meter_id" placeholder="可选" clearable filterable style="width: 100%">
            <el-option
              v-for="meter in meters"
              :key="meter.id"
              :label="`${meter.meter_no} - ${meter.location}`"
              :value="meter.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="用电量(kWh)">
          <el-input-number v-model="formData.consumption" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="单价(元/kWh)">
          <el-input-number v-model="formData.unit_price" :min="0" :precision="3" style="width: 100%" />
        </el-form-item>
        <el-form-item label="应收金额(元)" prop="receivable_amount">
          <el-input-number v-model="formData.receivable_amount" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="实收金额(元)" prop="received_amount">
          <el-input-number v-model="formData.received_amount" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="回款日期">
          <el-date-picker v-model="formData.received_date" type="date" value-format="YYYY-MM-DD" clearable style="width: 100%" />
        </el-form-item>
        <el-form-item label="单据号">
          <el-input v-model="formData.external_reference" placeholder="可选：收款流水号或账单号" />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="formData.description" type="textarea" :rows="3" placeholder="请输入说明" />
        </el-form-item>
        <template v-if="isEdit">
          <el-alert
            title="更正后会保留原值、新值、更正人和原因，便于复核。"
            type="warning"
            :closable="false"
            style="margin-bottom: 16px"
          />
          <el-form-item label="更正人">
            <el-input v-model="formData.correction_actor" placeholder="必填；启用登录后以登录账号为准" />
          </el-form-item>
          <el-form-item label="更正原因">
            <el-input v-model="formData.correction_reason" type="textarea" :rows="2" placeholder="必填：如回款流水复核、金额录入修正" />
          </el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <!-- Excel导入对话框 -->
    <el-dialog v-model="importDialogVisible" title="代收代付表格导入" width="1000px">
      <el-steps :active="importStep" finish-status="success" style="margin-bottom: 20px">
        <el-step title="上传文件" />
        <el-step title="预览数据" />
        <el-step title="导入完成" />
      </el-steps>

      <!-- Step 1: 上传文件 -->
      <div v-if="importStep === 0">
        <el-alert
          title="导入说明"
          type="info"
          :closable="false"
          style="margin-bottom: 20px"
        >
          <p>1. 点击"下载模板"获取Excel导入模板</p>
          <p>2. 分别填写应收金额、实收金额和回款日期</p>
          <p>3. 也可上传自定义 Excel/CSV；系统无法识别时会要求确认字段映射</p>
        </el-alert>

        <el-upload
          ref="uploadRef"
          drag
          :auto-upload="false"
          :limit="1"
          :on-change="handleFileChange"
          accept=".xlsx,.xls,.csv"
        >
          <el-icon class="el-icon--upload"><upload-filled /></el-icon>
          <div class="el-upload__text">
            拖拽文件到此处或 <em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">支持 xlsx/xls/csv，单次最多上传1个文件</div>
          </template>
        </el-upload>

        <!-- 小区名称输入框（可选） -->
        <el-form :model="importFormData" label-width="100px" style="margin-top: 20px">
          <el-form-item label="小区名称">
            <el-input
              v-model="importFormData.community_name"
              placeholder="可选：如果文件中没有小区名称列，请在此输入"
              clearable
            />
            <template #extra>
              <div style="color: #909399; font-size: 12px; margin-top: 5px">
                提示：如果文件包含"项目名称"或"小区名称"列，将优先使用文件中的内容
              </div>
            </template>
          </el-form-item>
        </el-form>

        <el-card v-if="mappingState.required" shadow="never" style="margin-top: 16px; border-color: #d97706">
          <template #header><strong>确认自定义表格字段</strong></template>
          <el-alert
            title="请把原表列名对应到系统字段，再次点击“预览数据”。应收或实收至少映射一项。"
            type="warning"
            :closable="false"
            style="margin-bottom: 14px"
          />
          <el-row :gutter="12">
            <el-col v-for="field in recoveryMappingFields" :key="field.key" :span="12">
              <el-form-item :label="field.label" :required="field.required" label-width="110px">
                <el-select v-model="mappingState.fields[field.key]" clearable filterable placeholder="选择原表列" style="width: 100%">
                  <el-option v-for="column in mappingState.columns" :key="column" :label="column" :value="column" />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>
        </el-card>
      </div>

      <!-- Step 2: 预览数据 -->
      <div v-if="importStep === 1">
        <el-alert
          :title="`数据验证完成：共${previewData.total}条，有效${previewData.valid}条，无效${previewData.invalid}条`"
          :type="previewData.invalid > 0 ? 'warning' : 'success'"
          :closable="false"
          style="margin-bottom: 20px"
        />

        <el-table
          :data="previewData.records"
          max-height="400"
          border
          style="width: 100%"
        >
          <el-table-column prop="row_num" label="行号" width="70" align="center" />
          <el-table-column prop="community_name" label="小区" width="100" />
          <el-table-column prop="record_date" label="日期" width="110" />
          <el-table-column prop="recovery_type" label="类型" width="120" />
          <el-table-column prop="customer_name" label="客户" width="120" />
          <el-table-column prop="receivable_amount" label="应收" width="100" align="right">
            <template #default="{ row }">
              {{ Number(row.receivable_amount || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column prop="received_amount" label="实收" width="100" align="right">
            <template #default="{ row }">
              {{ Number(row.received_amount || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column prop="outstanding_amount" label="未收" width="100" align="right">
            <template #default="{ row }">
              {{ Number(row.outstanding_amount || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="row.valid ? 'success' : 'danger'">
                {{ row.valid ? '有效' : '无效' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="errors" label="错误信息" min-width="200">
            <template #default="{ row }">
              <div v-if="row.errors.length > 0" style="color: #f56c6c">
                <div v-for="(err, idx) in row.errors" :key="idx">• {{ err }}</div>
              </div>
              <span v-else style="color: #67c23a">✓ 验证通过</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- Step 3: 导入完成 -->
      <div v-if="importStep === 2">
        <el-result
          :icon="importResult.success >= importResult.failed ? 'success' : 'warning'"
          :title="importResult.success >= importResult.failed ? '导入成功！' : '部分导入失败'"
        >
          <template #sub-title>
            <p>成功导入：{{ importResult.success }} 条</p>
            <p v-if="importResult.skipped > 0" style="color: #909399">跳过重复：{{ importResult.skipped }} 条</p>
            <p v-if="importResult.failed > 0" style="color: #f56c6c">失败：{{ importResult.failed }} 条</p>
          </template>
          <template #extra>
            <div v-if="importResult.errors.length > 0" style="max-height: 200px; overflow-y: auto; text-align: left">
              <el-alert type="error" :closable="false" style="margin-top: 20px">
                <template #title>错误详情</template>
                <div v-for="(err, idx) in importResult.errors" :key="idx">
                  {{ err }}
                </div>
              </el-alert>
            </div>
          </template>
        </el-result>
      </div>

      <template #footer>
        <div v-if="importStep === 0">
          <el-button @click="importDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handlePreviewImport" :loading="uploadLoading">
            下一步：预览数据
          </el-button>
        </div>
        <div v-if="importStep === 1">
          <el-button @click="importStep = 0">上一步</el-button>
          <el-button type="primary" @click="handleConfirmImport" :loading="importLoading">
            确认导入
          </el-button>
        </div>
        <div v-if="importStep === 2">
          <el-button type="primary" @click="handleImportComplete">完成</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi, incomeApi } from '@/api'
import { Plus, Download, Upload, UploadFilled } from '@element-plus/icons-vue'
import { downloadXlsx } from '@/utils/download'

const loading = ref(false)
const incomes = ref([])
const communities = ref([])
const meters = ref([])
const incomeTypes = ref({ default_types: [], used_types: [] })
const dialogVisible = ref(false)
const dialogTitle = ref('添加收入记录')
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)
const dateRange = ref(null)

// 分页状态
const pagination = ref({
  page: 1,
  page_size: 50,
  total: 0,
  total_pages: 0,
  has_prev: false,
  has_next: false
})

const filterForm = ref({
  community_id: null,
  income_type: null
})

const formData = ref({
  community_id: null,
  record_date: '',
  income_type: '',
  customer_name: '',
  meter_id: null,
  consumption: 0,
  unit_price: 0,
  receivable_amount: 0,
  received_amount: 0,
  received_date: '',
  external_reference: '',
  description: '',
  correction_actor: '',
  correction_reason: ''
})

const rules = {
  community_id: [{ required: true, message: '请选择小区', trigger: 'change' }],
  record_date: [{ required: true, message: '请选择日期', trigger: 'change' }],
  income_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  receivable_amount: [{ required: true, message: '请输入应收金额', trigger: 'blur' }],
  received_amount: [{ required: true, message: '请输入实收金额', trigger: 'blur' }]
}

const totalReceivable = computed(() => {
  return incomes.value.reduce((sum, item) => sum + Number(item.receivable_amount || 0), 0)
})

const totalReceived = computed(() => {
  return incomes.value.reduce((sum, item) => sum + Number(item.received_amount || 0), 0)
})

const totalOutstanding = computed(() => {
  return incomes.value.reduce((sum, item) => sum + Number(item.outstanding_amount || 0), 0)
})

const totalConsumption = computed(() => {
  return incomes.value.reduce((sum, item) => sum + (item.consumption || 0), 0)
})

const loadCommunities = async () => {
  try {
    // 加载所有小区，不分页（用于下拉选择）
    const result = await communityApi.list({ page_size: 200 })
    if (result.success) {
      communities.value = result.data
    }
  } catch (error) {
    console.error('加载小区列表失败:', error)
  }
}

const loadMeters = async () => {
  try {
    // 加载所有电表，不分页（用于下拉选择）
    const result = await meterApi.list({ page_size: 500 })
    if (result.success) {
      meters.value = result.data
    }
  } catch (error) {
    console.error('加载电表列表失败:', error)
  }
}

const loadIncomeTypes = async () => {
  try {
    const result = await incomeApi.getTypes()
    if (result.success) {
      incomeTypes.value = result.data
    }
  } catch (error) {
    console.error('加载收入类型失败:', error)
  }
}

const loadData = async () => {
  loading.value = true
  try {
    const params = {
      community_id: filterForm.value.community_id,
      income_type: filterForm.value.income_type,
      page: pagination.value.page,
      page_size: pagination.value.page_size
    }

    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }

    const result = await incomeApi.list(params)
    if (result.success) {
      incomes.value = result.data
      if (result.pagination) {
        pagination.value = result.pagination
      }
    }
  } catch (error) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const handlePageChange = (page) => {
  pagination.value.page = page
  loadData()
}

const handleSizeChange = (size) => {
  pagination.value.page_size = size
  pagination.value.page = 1
  loadData()
}

const getTypeIcon = (type) => {
  const typeObj = incomeTypes.value.default_types.find(t => t.value === type)
  return typeObj ? typeObj.icon : '📋'
}

const showAddDialog = () => {
  isEdit.value = false
  dialogTitle.value = '添加收入记录'
  formData.value = {
    community_id: null,
    record_date: '',
    income_type: '',
    customer_name: '',
    meter_id: null,
    consumption: 0,
    unit_price: 0,
    receivable_amount: 0,
    received_amount: 0,
    received_date: '',
    external_reference: '',
    description: '',
    correction_actor: '',
    correction_reason: ''
  }
  dialogVisible.value = true
}

const showEditDialog = (row) => {
  isEdit.value = true
  editId.value = row.id
  dialogTitle.value = '更正代收代付记录'
  let currentUser = null
  try { currentUser = JSON.parse(sessionStorage.getItem('current_user')) } catch { currentUser = null }
  formData.value = {
    ...row,
    correction_actor: currentUser?.username || currentUser?.display_name || '',
    correction_reason: ''
  }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value.validate()
  if (!valid) return
  if (isEdit.value && (!formData.value.correction_actor || formData.value.correction_reason.trim().length < 4)) {
    ElMessage.warning('请填写更正人和至少4个字符的更正原因')
    return
  }

  try {
    let result
    if (isEdit.value) {
      result = await incomeApi.update(editId.value, formData.value)
    } else {
      result = await incomeApi.create(formData.value)
    }

    if (result.success) {
      ElMessage.success(result.message || '操作成功')
      dialogVisible.value = false
      loadData()
    } else {
      ElMessage.error(result.message || '操作失败')
    }
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const handleDelete = async (id) => {
  try {
    const result = await incomeApi.delete(id)
    if (result.success) {
      ElMessage.success('删除成功')
      loadData()
    } else {
      ElMessage.error(result.message || '删除失败')
    }
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// Excel导入相关
const importDialogVisible = ref(false)
const importStep = ref(0)
const uploadRef = ref(null)
const uploadLoading = ref(false)
const importLoading = ref(false)
const uploadedFile = ref(null)
const importFormData = ref({
  community_name: ''
})
const recoveryMappingFields = [
  { key: 'community_name', label: '小区名称', required: false },
  { key: 'record_month', label: '费用月份', required: true },
  { key: 'recovery_type', label: '代收类型', required: false },
  { key: 'customer_name', label: '计费对象', required: false },
  { key: 'meter_no', label: '电表编号', required: false },
  { key: 'receivable_amount', label: '应收金额', required: false },
  { key: 'received_amount', label: '实收金额', required: false },
  { key: 'received_date', label: '回款日期', required: false },
  { key: 'consumption', label: '用电量', required: false },
  { key: 'unit_price', label: '单价', required: false },
  { key: 'external_reference', label: '单据号', required: false },
  { key: 'description', label: '备注', required: false }
]
const mappingState = ref({ required: false, columns: [], fields: {}, selectedSheet: '' })
const previewData = ref({
  total: 0,
  valid: 0,
  invalid: 0,
  communities: {},
  records: [],
  batch_id: ''
})
const importResult = ref({
  success: 0,
  failed: 0,
  errors: []
})

const downloadTemplate = async () => {
  try {
    const response = await incomeApi.downloadTemplate()
    await downloadXlsx(response, '代收代付导入模板.xlsx')
    ElMessage.success('已开始下载 Excel 模板，请在浏览器下载列表中打开')
  } catch (error) {
    ElMessage.error(error.message || '模板下载失败')
  }
}

const showImportDialog = () => {
  importStep.value = 0
  uploadedFile.value = null
  importFormData.value.community_name = ''
  mappingState.value = { required: false, columns: [], fields: {}, selectedSheet: '' }
  previewData.value = { total: 0, valid: 0, invalid: 0, communities: {}, records: [], batch_id: '' }
  importResult.value = { success: 0, failed: 0, errors: [] }
  importDialogVisible.value = true
}

const handleFileChange = (file) => {
  uploadedFile.value = file.raw
  mappingState.value = { required: false, columns: [], fields: {}, selectedSheet: '' }
}

const handlePreviewImport = async () => {
  if (!uploadedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }

  uploadLoading.value = true
  try {
    const formData = new FormData()
    formData.append('file', uploadedFile.value)
    if (importFormData.value.community_name) {
      formData.append('community_name', importFormData.value.community_name.trim())
    }
    if (mappingState.value.required) {
      formData.append('mapping', JSON.stringify(mappingState.value.fields))
      if (mappingState.value.selectedSheet) formData.append('sheet_name', mappingState.value.selectedSheet)
    }

    const result = await incomeApi.previewExcelImport(formData)

    if (result.success) {
      mappingState.value.required = false
      previewData.value = result.data
      importStep.value = 1

      if (result.data.invalid > 0) {
        ElMessage.warning(`有${result.data.invalid}条无效数据，请检查`)
      } else {
        ElMessage.success('数据验证通过，可以导入')
      }
    } else if (result.mapping_required) {
      mappingState.value = {
        required: true,
        columns: result.data?.columns || [],
        fields: { ...(result.data?.suggested_mapping || {}) },
        selectedSheet: result.data?.selected_sheet || ''
      }
      ElMessage.warning('请确认自定义表格字段映射后再次预览')
    } else {
      ElMessage.error(result.message || '文件解析失败')
    }
  } catch (error) {
    ElMessage.error('文件上传失败')
    console.error(error)
  } finally {
    uploadLoading.value = false
  }
}

const handleConfirmImport = async () => {
  // 检查是否有有效数据
  const validRecords = previewData.value.records.filter(r => r.valid)
  if (validRecords.length === 0) {
    ElMessage.warning('没有有效数据可导入')
    return
  }
  if (!previewData.value.batch_id) {
    ElMessage.error('导入批次已失效，请重新上传')
    return
  }

  importLoading.value = true
  try {
    const result = await incomeApi.importExcelData({ batch_id: previewData.value.batch_id })

    if (result.success) {
      importResult.value = result.results
      importStep.value = 2

      if (result.results.failed === 0) {
        ElMessage.success('全部导入成功')
      } else {
        ElMessage.warning('部分导入失败，请查看详情')
      }
    } else {
      ElMessage.error(result.message || '导入失败')
    }
  } catch (error) {
    ElMessage.error('导入失败')
    console.error(error)
  } finally {
    importLoading.value = false
  }
}

const handleImportComplete = () => {
  importDialogVisible.value = false
  pagination.value.page = 1  // 重置到第一页
  loadData()  // 重新加载数据
}

onMounted(() => {
  loadCommunities()
  loadMeters()
  loadIncomeTypes()
  loadData()
})
</script>

<style scoped>
.income-page {
  padding: 20px;
}
</style>
