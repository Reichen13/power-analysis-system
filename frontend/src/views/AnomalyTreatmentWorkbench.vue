<template>
  <div class="treatment-workbench">
    <!-- 统计卡片 -->
    <el-row :gutter="20" style="margin-bottom: 20px">
      <el-col :span="5">
        <el-card shadow="hover" class="stat-card pending" @click="filterByStatus('pending')">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="40"><Clock /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">待处理</div>
              <div class="stat-value">{{ statistics.pending || 0 }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="hover" class="stat-card processing" @click="filterByStatus('processing')">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="40"><Loading /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">处理中</div>
              <div class="stat-value">{{ statistics.processing || 0 }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="hover" class="stat-card resolved" @click="filterByStatus('resolved')">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="40"><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">已解决</div>
              <div class="stat-value">{{ statistics.resolved || 0 }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="hover" class="stat-card overdue" :class="{ 'alert-pulse': overdueStatistics.count > 0 }" @click="filterByOverdue">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="40"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">超期未处理</div>
              <div class="stat-value">{{ overdueStatistics.count || 0 }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" class="stat-card avg-days">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="40"><Timer /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">平均解决时间</div>
              <div class="stat-value">{{ statistics.avg_resolution_days || 0 }}<span style="font-size: 14px"> 天</span></div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选条件 -->
    <el-card shadow="never" style="margin-bottom: 20px">
      <el-form :model="filters" inline>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="所有状态" clearable style="width: 120px">
            <el-option label="待处理" value="pending" />
            <el-option label="处理中" value="processing" />
            <el-option label="已解决" value="resolved" />
            <el-option label="已关闭" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="filters.priority" placeholder="所有优先级" clearable style="width: 120px">
            <el-option label="紧急" value="urgent" />
            <el-option label="高" value="high" />
            <el-option label="普通" value="normal" />
            <el-option label="低" value="low" />
          </el-select>
        </el-form-item>
        <el-form-item label="超期状态">
          <el-select v-model="filters.overdue" placeholder="全部" clearable style="width: 120px">
            <el-option label="仅超期" value="overdue" />
            <el-option label="即将超期" value="due_soon" />
            <el-option label="未超期" value="not_overdue" />
          </el-select>
        </el-form-item>
        <el-form-item label="责任人">
          <el-input v-model="filters.assigned_to" placeholder="输入责任人" clearable style="width: 120px" />
        </el-form-item>
        <el-form-item label="电表编号">
          <el-input v-model="filters.meter_no" placeholder="输入电表编号" clearable style="width: 150px" />
        </el-form-item>
        <el-form-item label="日期范围">
          <el-date-picker
            v-model="filters.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 240px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadTreatments">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
          <el-button type="success" @click="showCreateDialog">新建处理记录</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 处理记录列表 -->
    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="treatments"
        stripe
        style="width: 100%"
        :row-class-name="getRowClassName"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div style="padding: 0 50px">
              <p><strong>异常描述：</strong>{{ row.anomaly_description || '无' }}</p>
              <p><strong>整改计划：</strong>{{ row.treatment_plan || '无' }}</p>
              <p><strong>已采取措施：</strong>{{ row.treatment_actions || '无' }}</p>
              <p v-if="row.notes"><strong>备注：</strong>{{ row.notes }}</p>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="meter_no" label="电表编号" width="120" />
        <el-table-column prop="meter_type" label="类型" width="80" />
        <el-table-column prop="location" label="位置" width="150" show-overflow-tooltip />
        <el-table-column prop="anomaly_date" label="异常日期" width="110" />
        <el-table-column prop="anomaly_type" label="异常类型" width="120">
          <template #default="{ row }">
            <el-tag :type="getAnomalyTypeColor(row.anomaly_type)" size="small">
              {{ getAnomalyTypeName(row.anomaly_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusName(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="priority" label="优先级" width="90">
          <template #default="{ row }">
            <el-tag :type="getPriorityType(row.priority)" size="small">
              {{ getPriorityName(row.priority) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="assigned_to" label="责任人" width="100" />
        <el-table-column prop="due_date" label="截止日期" width="110">
          <template #default="{ row }">
            <span v-if="row.due_date" :class="getDueDateClass(row)">
              {{ row.due_date }}
              <el-icon v-if="row.is_overdue" style="color: #F56C6C; margin-left: 4px"><Warning /></el-icon>
            </span>
            <span v-else style="color: #999">未设置</span>
          </template>
        </el-table-column>
        <el-table-column prop="overdue_days" label="超期" width="80">
          <template #default="{ row }">
            <el-tag v-if="row.is_overdue" type="danger" size="small">
              {{ row.overdue_days }} 天
            </el-tag>
            <span v-else-if="getDaysUntilDue(row) !== null && getDaysUntilDue(row) <= 3" style="color: #E6A23C">
              剩 {{ getDaysUntilDue(row) }} 天
            </span>
            <span v-else style="color: #999">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewDetail(row)">详情</el-button>
            <el-button size="small" type="primary" @click="editTreatment(row)">编辑</el-button>
            <el-button
              v-if="row.status === 'resolved'"
              size="small"
              type="success"
              @click="verifyEffect(row)"
            >
              验证效果
            </el-button>
            <el-button size="small" type="danger" @click="deleteTreatment(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="margin-top: 20px; text-align: right">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadTreatments"
          @current-change="loadTreatments"
        />
      </div>
    </el-card>

    <!-- 新建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新建处理记录' : '编辑处理记录'"
      width="700px"
    >
      <el-form :model="formData" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="选择小区">
          <el-select
            v-model="selectedCommunityId"
            filterable
            placeholder="选择小区（可筛选）"
            style="width: 100%"
            clearable
            @change="loadMeters"
          >
            <el-option
              v-for="community in communities"
              :key="community.id"
              :label="community.name"
              :value="community.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="电表" prop="meter_id">
          <el-select
            v-model="formData.meter_id"
            filterable
            placeholder="选择电表"
            style="width: 100%"
            @change="onMeterChange"
          >
            <el-option
              v-for="meter in meters"
              :key="meter.id"
              :label="`${meter.meter_no} - ${meter.meter_type} - ${meter.location}`"
              :value="meter.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="异常日期" prop="anomaly_date">
          <el-date-picker
            v-model="formData.anomaly_date"
            type="date"
            placeholder="选择异常日期"
            style="width: 100%"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item label="异常类型" prop="anomaly_type">
          <el-select v-model="formData.anomaly_type" placeholder="选择异常类型" style="width: 100%">
            <el-option label="持续高耗用" value="continuous_high" />
            <el-option label="突增" value="sudden_increase" />
            <el-option label="持续下降" value="continuous_decrease" />
            <el-option label="突降" value="sudden_decrease" />
            <el-option label="极端值" value="extreme_value" />
          </el-select>
        </el-form-item>
        <el-form-item label="异常描述">
          <el-input v-model="formData.anomaly_description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="优先级" prop="priority">
          <el-radio-group v-model="formData.priority">
            <el-radio label="low">低</el-radio>
            <el-radio label="normal">普通</el-radio>
            <el-radio label="high">高</el-radio>
            <el-radio label="urgent">紧急</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="责任人" prop="assigned_to">
          <el-input v-model="formData.assigned_to" placeholder="输入责任人姓名" />
        </el-form-item>
        <el-form-item label="整改计划">
          <el-input v-model="formData.treatment_plan" type="textarea" :rows="3" placeholder="详细描述整改计划" />
          <div style="margin-top: 8px">
            <el-button size="small" @click="showTemplateDialog">
              <el-icon><Document /></el-icon>
              从模板库选择
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="formData.notes" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="处理记录详情"
      width="800px"
    >
      <el-descriptions :column="2" border v-if="currentTreatment">
        <el-descriptions-item label="电表编号">{{ currentTreatment.meter_no }}</el-descriptions-item>
        <el-descriptions-item label="电表类型">{{ currentTreatment.meter_type }}</el-descriptions-item>
        <el-descriptions-item label="位置" :span="2">{{ currentTreatment.location }}</el-descriptions-item>
        <el-descriptions-item label="异常日期">{{ currentTreatment.anomaly_date }}</el-descriptions-item>
        <el-descriptions-item label="异常类型">
          <el-tag :type="getAnomalyTypeColor(currentTreatment.anomaly_type)" size="small">
            {{ getAnomalyTypeName(currentTreatment.anomaly_type) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="异常用电量">{{ currentTreatment.anomaly_consumption }} kWh</el-descriptions-item>
        <el-descriptions-item label="Z-Score">{{ currentTreatment.anomaly_z_score }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="getStatusType(currentTreatment.status)" size="small">
            {{ getStatusName(currentTreatment.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="优先级">
          <el-tag :type="getPriorityType(currentTreatment.priority)" size="small">
            {{ getPriorityName(currentTreatment.priority) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="责任人">{{ currentTreatment.assigned_to || '未分配' }}</el-descriptions-item>
        <el-descriptions-item label="已开启">{{ currentTreatment.days_open }} 天</el-descriptions-item>
        <el-descriptions-item label="异常描述" :span="2">
          {{ currentTreatment.anomaly_description || '无' }}
        </el-descriptions-item>
        <el-descriptions-item label="整改计划" :span="2">
          <div style="white-space: pre-wrap">{{ currentTreatment.treatment_plan || '无' }}</div>
        </el-descriptions-item>
        <el-descriptions-item label="已采取措施" :span="2">
          <div style="white-space: pre-wrap">{{ currentTreatment.treatment_actions || '无' }}</div>
        </el-descriptions-item>
        <el-descriptions-item label="整改成本" v-if="currentTreatment.treatment_cost">
          ¥{{ currentTreatment.treatment_cost }}
        </el-descriptions-item>
        <el-descriptions-item label="验证日期" v-if="currentTreatment.verification_date">
          {{ currentTreatment.verification_date }}
        </el-descriptions-item>
        <el-descriptions-item label="验证结果" :span="2" v-if="currentTreatment.verification_result">
          {{ currentTreatment.verification_result }}
        </el-descriptions-item>
        <el-descriptions-item label="效果评分" v-if="currentTreatment.effectiveness_score">
          <el-rate v-model="currentTreatment.effectiveness_score" disabled />
        </el-descriptions-item>
        <el-descriptions-item label="备注" :span="2" v-if="currentTreatment.notes">
          {{ currentTreatment.notes }}
        </el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ currentTreatment.created_at }}</el-descriptions-item>
        <el-descriptions-item label="更新时间">{{ currentTreatment.updated_at }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <!-- 验证效果对话框 -->
    <el-dialog
      v-model="verifyDialogVisible"
      title="验证整改效果"
      width="600px"
    >
      <el-form :model="verifyFormData" :rules="verifyFormRules" ref="verifyFormRef" label-width="100px">
        <el-form-item label="验证日期" prop="verification_date">
          <el-date-picker
            v-model="verifyFormData.verification_date"
            type="date"
            placeholder="选择验证日期"
            style="width: 100%"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item label="验证结果" prop="verification_result">
          <el-input v-model="verifyFormData.verification_result" type="textarea" :rows="4" placeholder="描述验证结果" />
        </el-form-item>
        <el-form-item label="效果评分" prop="effectiveness_score">
          <el-rate v-model="verifyFormData.effectiveness_score" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="verifyDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitVerify">确定</el-button>
      </template>
    </el-dialog>

    <!-- 模板选择对话框 -->
    <el-dialog
      v-model="templateDialogVisible"
      title="选择整改措施模板"
      width="900px"
    >
      <el-form :inline="true" style="margin-bottom: 20px">
        <el-form-item label="电表类型">
          <el-select v-model="templateFilter.category" placeholder="全部类型" clearable style="width: 150px" @change="loadTemplates">
            <el-option label="照明" value="照明" />
            <el-option label="电梯" value="电梯" />
            <el-option label="水泵" value="水泵" />
            <el-option label="配电设备" value="配电设备" />
            <el-option label="通用" value="通用" />
          </el-select>
        </el-form-item>
        <el-form-item label="异常类型">
          <el-select v-model="templateFilter.anomaly_type" placeholder="全部异常" clearable style="width: 150px" @change="loadTemplates">
            <el-option label="持续高耗用" value="continuous_high" />
            <el-option label="突增" value="sudden_increase" />
            <el-option label="极端值" value="extreme_value" />
          </el-select>
        </el-form-item>
      </el-form>

      <el-table :data="templates" border stripe max-height="400">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="title" label="方案名称" min-width="200" />
        <el-table-column prop="category" label="适用类型" width="100" />
        <el-table-column prop="anomaly_type" label="异常类型" width="120">
          <template #default="{ row }">
            <el-tag :type="getAnomalyTypeColor(row.anomaly_type)" size="small">
              {{ getAnomalyTypeName(row.anomaly_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="estimated_cost" label="预估成本" width="100" align="right">
          <template #default="{ row }">
            {{ row.estimated_cost ? `¥${row.estimated_cost}` : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="estimated_duration" label="预估工期" width="100" />
        <el-table-column prop="usage_count" label="使用次数" width="100" align="center" />
        <el-table-column prop="avg_effectiveness" label="平均效果" width="100" align="center">
          <template #default="{ row }">
            {{ row.avg_effectiveness ? `${row.avg_effectiveness}★` : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="viewTemplate(row)">查看详情</el-button>
            <el-button type="success" size="small" @click="applyTemplate(row)">应用</el-button>
          </template>
        </el-table-column>
      </el-table>

      <template #footer>
        <el-button @click="templateDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 模板详情对话框 -->
    <el-dialog
      v-model="templateDetailDialogVisible"
      title="整改方案详情"
      width="700px"
    >
      <el-descriptions :column="2" border v-if="selectedTemplate">
        <el-descriptions-item label="方案名称" :span="2">{{ selectedTemplate.title }}</el-descriptions-item>
        <el-descriptions-item label="适用类型">{{ selectedTemplate.category }}</el-descriptions-item>
        <el-descriptions-item label="异常类型">
          <el-tag :type="getAnomalyTypeColor(selectedTemplate.anomaly_type)" size="small">
            {{ getAnomalyTypeName(selectedTemplate.anomaly_type) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="预估成本">
          {{ selectedTemplate.estimated_cost ? `¥${selectedTemplate.estimated_cost}` : '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="预估工期">{{ selectedTemplate.estimated_duration }}</el-descriptions-item>
        <el-descriptions-item label="使用次数">{{ selectedTemplate.usage_count }}</el-descriptions-item>
        <el-descriptions-item label="平均效果">
          {{ selectedTemplate.avg_effectiveness ? `${selectedTemplate.avg_effectiveness}★` : '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="详细描述" :span="2">
          <div style="white-space: pre-wrap">{{ selectedTemplate.description }}</div>
        </el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button @click="templateDetailDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="applyTemplate(selectedTemplate)">应用此模板</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import { Warning } from '@element-plus/icons-vue'

const route = useRoute()
const API_BASE_URL = 'http://127.0.0.1:5000/api'

// 数据
const loading = ref(false)
const treatments = ref([])
const meters = ref([])
const communities = ref([])
const templates = ref([])
const selectedCommunityId = ref(null)
const statistics = reactive({
  total: 0,
  pending: 0,
  processing: 0,
  resolved: 0,
  closed: 0,
  avg_resolution_days: 0
})

// 超期统计
const overdueStatistics = reactive({
  count: 0,
  maxDays: 0
})

// 筛选条件
const filters = reactive({
  status: '',
  priority: '',
  assigned_to: '',
  meter_no: '',
  dateRange: [],
  overdue: ''
})

// 分页
const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

// 对话框
const dialogVisible = ref(false)
const dialogMode = ref('create')
const detailDialogVisible = ref(false)
const verifyDialogVisible = ref(false)
const templateDialogVisible = ref(false)
const templateDetailDialogVisible = ref(false)
const currentTreatment = ref(null)
const selectedTemplate = ref(null)

// 模板筛选
const templateFilter = reactive({
  category: '',
  anomaly_type: ''
})

// 表单
const formRef = ref(null)
const formData = reactive({
  meter_id: null,
  anomaly_date: '',
  anomaly_type: '',
  anomaly_description: '',
  priority: 'normal',
  assigned_to: '',
  treatment_plan: '',
  notes: '',
  // 新增字段
  root_cause_category: '',
  root_cause_subcategory: '',
  root_cause_notes: '',
  baseline_consumption: null,
  due_date: ''
})

const formRules = {
  meter_id: [{ required: true, message: '请选择电表', trigger: 'change' }],
  anomaly_date: [{ required: true, message: '请选择异常日期', trigger: 'change' }],
  anomaly_type: [{ required: true, message: '请选择异常类型', trigger: 'change' }],
  priority: [{ required: true, message: '请选择优先级', trigger: 'change' }]
}

const verifyFormRef = ref(null)
const verifyFormData = reactive({
  verification_date: '',
  verification_result: '',
  effectiveness_score: 3,
  // 新增：效果量化字段
  post_treatment_consumption: null,
  post_treatment_period: '',
  unit_price: 0.8
})

const verifyFormRules = {
  verification_date: [{ required: true, message: '请选择验证日期', trigger: 'change' }],
  verification_result: [{ required: true, message: '请输入验证结果', trigger: 'blur' }],
  effectiveness_score: [{ required: true, message: '请评分', trigger: 'change' }]
}

// 根本原因分类选项
const rootCauseCategories = [
  { value: 'seasonal', label: '季节性因素', description: '正常的季节性波动，通常无需处理' },
  { value: 'equipment', label: '设备因素', description: '设备相关问题，需要检修或更换' },
  { value: 'human', label: '人为因素', description: '人为操作导致的异常' },
  { value: 'management', label: '管理因素', description: '管理或计费相关变化' },
  { value: 'unknown', label: '待确认', description: '需要现场核查确认原因' }
]

const rootCauseSubcategories = {
  seasonal: [
    { value: 'normal_seasonal', label: '正常季节波动' },
    { value: 'extreme_weather', label: '极端天气影响' },
    { value: 'holiday_effect', label: '节假日影响' }
  ],
  equipment: [
    { value: 'equipment_fault', label: '设备故障' },
    { value: 'equipment_aging', label: '设备老化' },
    { value: 'parameter_abnormal', label: '参数异常' },
    { value: 'new_equipment', label: '新增设备' }
  ],
  human: [
    { value: 'unauthorized_use', label: '违规用电' },
    { value: 'temporary_construction', label: '临时施工' },
    { value: 'data_entry_error', label: '数据录入错误' }
  ],
  management: [
    { value: 'billing_change', label: '计费方式变更' },
    { value: 'price_adjustment', label: '电价调整' },
    { value: 'meter_reading_cycle', label: '抄表周期异常' }
  ],
  unknown: [
    { value: 'unknown', label: '待确认' }
  ]
}

// 加载统计数据
const loadStatistics = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/anomaly-treatments/statistics`)
    if (response.data.success) {
      Object.assign(statistics, response.data.statistics)
    }
  } catch (error) {
    console.error('加载统计数据失败:', error)
  }
}

// 加载超期统计
const loadOverdueStatistics = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/anomaly-treatments/overdue`)
    if (response.data.success) {
      overdueStatistics.count = response.data.count
      if (response.data.data && response.data.data.length > 0) {
        overdueStatistics.maxDays = Math.max(...response.data.data.map(t => t.overdue_days || 0))
      }
    }
  } catch (error) {
    console.error('加载超期统计失败:', error)
  }
}

// 加载处理记录
const loadTreatments = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
      ...filters
    }

    // 处理日期范围
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.start_date = filters.dateRange[0]
      params.end_date = filters.dateRange[1]
    }
    delete params.dateRange

    // 处理超期筛选
    if (filters.overdue) {
      params.overdue_filter = filters.overdue
    }
    delete params.overdue

    const response = await axios.get(`${API_BASE_URL}/anomaly-treatments`, { params })
    if (response.data.success) {
      treatments.value = response.data.data
      pagination.total = response.data.pagination.total
    }
  } catch (error) {
    ElMessage.error('加载数据失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 加载电表列表
const loadMeters = async () => {
  try {
    const params = { page_size: 1000 }
    if (selectedCommunityId.value) {
      params.community_id = selectedCommunityId.value
    }
    const response = await axios.get(`${API_BASE_URL}/meter/`, { params })
    if (response.data.success) {
      meters.value = response.data.data
    }
  } catch (error) {
    console.error('加载电表列表失败:', error)
    ElMessage.error('加载电表列表失败')
  }
}

// 加载小区列表
const loadCommunities = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/community/?page_size=100`)
    if (response.data.success) {
      communities.value = response.data.data
    }
  } catch (error) {
    console.error('加载小区列表失败:', error)
  }
}

// 加载模板列表
const loadTemplates = async () => {
  try {
    const params = {}
    if (templateFilter.category) {
      params.category = templateFilter.category
    }
    if (templateFilter.anomaly_type) {
      params.anomaly_type = templateFilter.anomaly_type
    }

    const response = await axios.get(`${API_BASE_URL}/treatment-templates`, { params })
    if (response.data.success) {
      templates.value = response.data.templates
    }
  } catch (error) {
    console.error('加载模板列表失败:', error)
  }
}

// 重置筛选
const resetFilters = () => {
  filters.status = ''
  filters.priority = ''
  filters.assigned_to = ''
  filters.meter_no = ''
  filters.dateRange = []
  filters.overdue = ''
  pagination.page = 1
  loadTreatments()
}

// 按状态筛选
const filterByStatus = (status) => {
  resetFilters()
  filters.status = status
  loadTreatments()
}

// 按超期筛选
const filterByOverdue = () => {
  resetFilters()
  filters.overdue = 'overdue'
  loadTreatments()
}

// 显示新建对话框
const showCreateDialog = () => {
  dialogMode.value = 'create'
  resetFormData()
  selectedCommunityId.value = null
  loadCommunities()
  loadMeters()
  dialogVisible.value = true
}

// 编辑处理记录
const editTreatment = (row) => {
  dialogMode.value = 'edit'
  Object.assign(formData, {
    id: row.id,
    meter_id: row.meter_id,
    anomaly_date: row.anomaly_date,
    anomaly_type: row.anomaly_type,
    anomaly_description: row.anomaly_description,
    priority: row.priority,
    assigned_to: row.assigned_to,
    treatment_plan: row.treatment_plan,
    notes: row.notes
  })

  // 加载小区和电表数据
  loadCommunities()

  // 根据电表ID找到对应的小区
  const meter = meters.value.find(m => m.id === row.meter_id)
  if (meter) {
    selectedCommunityId.value = meter.community_id
  }
  loadMeters()

  dialogVisible.value = true
}

// 查看详情
const viewDetail = (row) => {
  currentTreatment.value = row
  detailDialogVisible.value = true
}

// 验证效果
const verifyEffect = (row) => {
  currentTreatment.value = row
  verifyFormData.verification_date = new Date().toISOString().split('T')[0]
  verifyFormData.verification_result = ''
  verifyFormData.effectiveness_score = 3
  verifyDialogVisible.value = true
}

// 显示模板选择对话框
const showTemplateDialog = () => {
  // 根据当前表单数据智能筛选
  if (formData.meter_id) {
    const selectedMeter = meters.value.find(m => m.id === formData.meter_id)
    if (selectedMeter) {
      templateFilter.category = selectedMeter.meter_type
    }
  }
  if (formData.anomaly_type) {
    templateFilter.anomaly_type = formData.anomaly_type
  }

  loadTemplates()
  templateDialogVisible.value = true
}

// 查看模板详情
const viewTemplate = (template) => {
  selectedTemplate.value = template
  templateDetailDialogVisible.value = true
}

// 应用模板
const applyTemplate = (template) => {
  // 填充整改计划
  let plan = `【方案名称】${template.title}\n\n`
  plan += `【详细描述】\n${template.description}\n\n`

  if (template.estimated_cost) {
    plan += `【预估成本】¥${template.estimated_cost}\n`
  }
  if (template.estimated_duration) {
    plan += `【预估工期】${template.estimated_duration}\n`
  }

  formData.treatment_plan = plan

  // 关闭对话框
  templateDialogVisible.value = false
  templateDetailDialogVisible.value = false

  ElMessage.success('已应用模板方案')
}

// 删除处理记录
const deleteTreatment = async (row) => {
  try {
    await ElMessageBox.confirm('确认删除该处理记录吗？', '提示', {
      type: 'warning'
    })
    const response = await axios.delete(`${API_BASE_URL}/anomaly-treatments/${row.id}`)
    if (response.data.success) {
      ElMessage.success('删除成功')
      loadTreatments()
      loadStatistics()
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
      console.error(error)
    }
  }
}

// 提交表单
const submitForm = async () => {
  await formRef.value.validate()
  try {
    const data = { ...formData }
    let response
    if (dialogMode.value === 'create') {
      response = await axios.post(`${API_BASE_URL}/anomaly-treatments`, data)
    } else {
      response = await axios.put(`${API_BASE_URL}/anomaly-treatments/${data.id}`, data)
    }
    if (response.data.success) {
      ElMessage.success(dialogMode.value === 'create' ? '创建成功' : '更新成功')
      dialogVisible.value = false
      loadTreatments()
      loadStatistics()
    }
  } catch (error) {
    ElMessage.error(dialogMode.value === 'create' ? '创建失败' : '更新失败')
    console.error(error)
  }
}

// 提交验证
const submitVerify = async () => {
  await verifyFormRef.value.validate()
  try {
    const response = await axios.post(
      `${API_BASE_URL}/anomaly-treatments/${currentTreatment.value.id}/verify`,
      verifyFormData
    )
    if (response.data.success) {
      ElMessage.success('验证成功')
      verifyDialogVisible.value = false
      loadTreatments()
      loadStatistics()
    }
  } catch (error) {
    ElMessage.error('验证失败')
    console.error(error)
  }
}

// 重置表单
const resetFormData = () => {
  Object.assign(formData, {
    meter_id: null,
    anomaly_date: '',
    anomaly_type: '',
    anomaly_description: '',
    priority: 'normal',
    assigned_to: '',
    treatment_plan: '',
    notes: ''
  })
}

// 电表变化
const onMeterChange = (meterId) => {
  // 可以在这里自动加载电表的异常数据
}

// 辅助函数
const getStatusType = (status) => {
  const map = {
    pending: 'info',
    processing: 'warning',
    resolved: 'success',
    closed: ''
  }
  return map[status] || ''
}

const getStatusName = (status) => {
  const map = {
    pending: '待处理',
    processing: '处理中',
    resolved: '已解决',
    closed: '已关闭'
  }
  return map[status] || status
}

const getPriorityType = (priority) => {
  const map = {
    urgent: 'danger',
    high: 'warning',
    normal: '',
    low: 'info'
  }
  return map[priority] || ''
}

const getPriorityName = (priority) => {
  const map = {
    urgent: '紧急',
    high: '高',
    normal: '普通',
    low: '低'
  }
  return map[priority] || priority
}

const getAnomalyTypeColor = (type) => {
  const map = {
    continuous_high: 'danger',
    sudden_increase: 'warning',
    continuous_decrease: 'success',
    sudden_decrease: 'info',
    extreme_value: 'danger'
  }
  return map[type] || ''
}

const getAnomalyTypeName = (type) => {
  const map = {
    continuous_high: '持续高耗用',
    sudden_increase: '突增',
    continuous_decrease: '持续下降',
    sudden_decrease: '突降',
    extreme_value: '极端值'
  }
  return map[type] || type
}

// 超期相关辅助函数
const getRowClassName = ({ row }) => {
  if (row.is_overdue) {
    return 'overdue-row'
  }
  const daysUntilDue = getDaysUntilDue(row)
  if (daysUntilDue !== null && daysUntilDue <= 3 && daysUntilDue >= 0) {
    return 'due-soon-row'
  }
  return ''
}

const getDueDateClass = (row) => {
  if (row.is_overdue) {
    return 'overdue-date'
  }
  const daysUntilDue = getDaysUntilDue(row)
  if (daysUntilDue !== null && daysUntilDue <= 3) {
    return 'due-soon-date'
  }
  return ''
}

const getDaysUntilDue = (row) => {
  if (!row.due_date || row.status === 'resolved' || row.status === 'closed') {
    return null
  }
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const dueDate = new Date(row.due_date)
  dueDate.setHours(0, 0, 0, 0)
  const diffTime = dueDate - today
  const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24))
  return diffDays
}

// 生命周期
onMounted(() => {
  loadStatistics()
  loadOverdueStatistics()
  loadCommunities()
  loadTemplates()

  // 检查URL参数是否有超期筛选
  if (route.query.filter === 'overdue') {
    filters.overdue = 'overdue'
  }

  loadTreatments()

  // 检查是否从异常仪表盘跳转过来
  if (route.query.action === 'create' && route.query.data) {
    try {
      const treatmentData = JSON.parse(route.query.data)

      // 加载小区和电表数据
      loadCommunities().then(() => {
        // 延迟打开对话框，确保电表列表已加载
        setTimeout(async () => {
          // 如果有meter_id，先查找对应的电表信息以获取小区ID
          if (treatmentData.meter_id) {
            try {
              const meterResponse = await axios.get(`${API_BASE_URL}/meter/${treatmentData.meter_id}`)
              if (meterResponse.data.success) {
                const meterInfo = meterResponse.data.data
                selectedCommunityId.value = meterInfo.community_id
                await loadMeters()
              }
            } catch (error) {
              console.error('加载电表信息失败:', error)
            }
          }

          // 填充表单数据
          formData.meter_id = treatmentData.meter_id
          formData.anomaly_date = treatmentData.anomaly_date
          formData.anomaly_type = treatmentData.anomaly_type || 'unknown'
          formData.anomaly_description = treatmentData.anomaly_description || ''
          formData.priority = treatmentData.priority || 'normal'
          formData.baseline_consumption = treatmentData.baseline_mean || null

          // 自动填充根本原因分类
          if (treatmentData.suggested_root_cause) {
            formData.root_cause_category = treatmentData.suggested_root_cause.category || ''
            formData.root_cause_subcategory = treatmentData.suggested_root_cause.subcategory || ''
          }

          // 自动设置处理期限（根据优先级）
          const dueDays = { urgent: 3, high: 7, normal: 14, low: 30 }
          const days = dueDays[formData.priority] || 14
          const dueDate = new Date()
          dueDate.setDate(dueDate.getDate() + days)
          formData.due_date = dueDate.toISOString().split('T')[0]

          // 自动生成整改建议
          if (treatmentData.anomaly_reasons && treatmentData.anomaly_reasons.length > 0) {
            const suggestions = treatmentData.anomaly_reasons
              .map((r, idx) => `${idx + 1}. ${r.action_suggestion || r.description || ''}`)
              .join('\n')
            formData.treatment_plan = `针对异常情况建议采取以下措施：\n${suggestions}`
          }

          // 打开创建对话框
          dialogMode.value = 'create'
          dialogVisible.value = true

          ElMessage.success('已自动填充异常数据，请补充责任人等信息')
        }, 500)
      })
    } catch (error) {
      console.error('解析异常数据失败:', error)
      ElMessage.error('加载异常数据失败')
    }
  }
})
</script>

<style scoped>
.treatment-workbench {
  padding: 20px;
}

.stat-card {
  cursor: pointer;
  transition: all 0.3s;
}

.stat-card:hover {
  transform: translateY(-5px);
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 20px;
}

.stat-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 60px;
  height: 60px;
  border-radius: 50%;
}

.stat-card.pending .stat-icon {
  background-color: #e6f7ff;
  color: #1890ff;
}

.stat-card.processing .stat-icon {
  background-color: #fff7e6;
  color: #fa8c16;
}

.stat-card.resolved .stat-icon {
  background-color: #f6ffed;
  color: #52c41a;
}

.stat-card.avg-days .stat-icon {
  background-color: #f9f0ff;
  color: #722ed1;
}

.stat-card.overdue .stat-icon {
  background-color: #fff1f0;
  color: #f5222d;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 14px;
  color: #666;
  margin-bottom: 8px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
}

/* 超期相关样式 */
.alert-pulse {
  animation: pulse 2s infinite;
  border: 2px solid #F56C6C;
}

@keyframes pulse {
  0% {
    box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.4);
  }
  70% {
    box-shadow: 0 0 0 10px rgba(245, 108, 108, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(245, 108, 108, 0);
  }
}

:deep(.overdue-row) {
  background-color: #fff1f0 !important;
}

:deep(.overdue-row:hover > td) {
  background-color: #ffccc7 !important;
}

:deep(.due-soon-row) {
  background-color: #fffbe6 !important;
}

:deep(.due-soon-row:hover > td) {
  background-color: #fff1b8 !important;
}

.overdue-date {
  color: #f5222d;
  font-weight: bold;
}

.due-soon-date {
  color: #faad14;
}
</style>
