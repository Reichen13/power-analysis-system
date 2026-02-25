<template>
  <div class="report-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>综合报表</h2>
      <p class="subtitle">生成并导出电耗分析综合报表</p>
    </div>

    <!-- 筛选条件 -->
    <el-card shadow="never" style="margin-bottom: 20px">
      <el-form :inline="true">
        <el-form-item label="小区">
          <el-select v-model="filters.community_id" placeholder="全部小区" clearable style="width: 200px">
            <el-option
              v-for="community in communities"
              :key="community.id"
              :label="community.name"
              :value="community.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="日期范围">
          <el-date-picker
            v-model="filters.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 260px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="generateReport" :loading="loading">
            <el-icon><Refresh /></el-icon>
            生成综合报告
          </el-button>
          <el-button type="success" @click="exportExcel" :disabled="!reportData">
            <el-icon><Download /></el-icon>
            导出综合Excel
          </el-button>
          <el-button type="warning" @click="exportMonthlyFeeSummary" :disabled="!filters.community_id">
            <el-icon><Calendar /></el-icon>
            导出电表月度汇总
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 报表内容 -->
    <div v-if="reportData" class="report-content">
      <!-- 报表头部 -->
      <el-card style="margin-bottom: 20px">
        <div class="report-header">
          <h3>{{ reportData.report_title }}</h3>
          <p>报表期间：{{ reportData.period }}</p>
          <p>生成时间：{{ reportData.generated_at }}</p>
        </div>
      </el-card>

      <!-- 基础统计 -->
      <el-card style="margin-bottom: 20px">
        <template #header>
          <span>{{ reportData.sections.basic_stats.title }}</span>
        </template>
        <el-row :gutter="20">
          <el-col :span="4">
            <el-statistic title="小区数量" :value="reportData.sections.basic_stats.community_count" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="电表数量" :value="reportData.sections.basic_stats.meter_count" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="数据记录" :value="reportData.sections.basic_stats.record_count" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="总用电量 (kWh)" :value="reportData.sections.basic_stats.total_consumption" :precision="2" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="总电费 (元)" :value="reportData.sections.basic_stats.total_amount" :precision="2" prefix="¥" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="平均每表用电量" :value="reportData.sections.basic_stats.avg_consumption_per_meter" :precision="2" suffix="kWh" />
          </el-col>
        </el-row>
      </el-card>

      <!-- 成本分析 -->
      <el-row :gutter="20" style="margin-bottom: 20px">
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>{{ reportData.sections.cost_analysis.title }}</span>
            </template>
            <el-table :data="reportData.sections.cost_analysis.by_type" stripe size="small">
              <el-table-column prop="meter_type" label="电表类型" />
              <el-table-column prop="consumption" label="用电量 (kWh)" align="right">
                <template #default="{ row }">
                  {{ formatNumber(row.consumption) }}
                </template>
              </el-table-column>
              <el-table-column prop="amount" label="电费 (元)" align="right">
                <template #default="{ row }">
                  {{ formatMoney(row.amount) }}
                </template>
              </el-table-column>
              <el-table-column prop="percent" label="占比" align="center" width="100">
                <template #default="{ row }">
                  {{ row.percent }}%
                </template>
              </el-table-column>
            </el-table>
            <div style="margin-top: 16px; padding-top: 16px; border-top: 1px solid #eee">
              <el-row :gutter="20">
                <el-col :span="8">
                  <div class="summary-item">
                    <span class="label">总成本</span>
                    <span class="value">{{ formatMoney(reportData.sections.cost_analysis.total_cost) }}</span>
                  </div>
                </el-col>
                <el-col :span="8">
                  <div class="summary-item">
                    <span class="label">总收入</span>
                    <span class="value success">{{ formatMoney(reportData.sections.cost_analysis.total_income) }}</span>
                  </div>
                </el-col>
                <el-col :span="8">
                  <div class="summary-item">
                    <span class="label">净负担</span>
                    <span class="value warning">{{ formatMoney(reportData.sections.cost_analysis.net_burden) }}</span>
                  </div>
                </el-col>
              </el-row>
            </div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>{{ reportData.sections.anomaly_stats.title }}</span>
            </template>
            <el-row :gutter="20">
              <el-col :span="8">
                <el-statistic title="异常总数" :value="reportData.sections.anomaly_stats.total_count" />
              </el-col>
              <el-col :span="8">
                <el-statistic title="超期数量" :value="reportData.sections.anomaly_stats.overdue_count" value-style="color: #F56C6C" />
              </el-col>
              <el-col :span="8">
                <el-statistic title="解决率" :value="reportData.sections.anomaly_stats.resolution_rate" suffix="%" />
              </el-col>
            </el-row>
            <el-divider />
            <div class="status-breakdown">
              <h4>按状态分布</h4>
              <el-row :gutter="10">
                <el-col :span="6" v-for="(count, status) in reportData.sections.anomaly_stats.by_status" :key="status">
                  <el-tag :type="getStatusTagType(status)" size="large" style="width: 100%; text-align: center">
                    {{ getStatusLabel(status) }}: {{ count }}
                  </el-tag>
                </el-col>
              </el-row>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 整改效果 -->
      <el-card style="margin-bottom: 20px">
        <template #header>
          <span>{{ reportData.sections.treatment_effect.title }}</span>
        </template>
        <el-row :gutter="20">
          <el-col :span="4">
            <el-statistic title="已验证数量" :value="reportData.sections.treatment_effect.verified_count" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="节省用电量 (kWh)" :value="reportData.sections.treatment_effect.total_consumption_reduction" :precision="2" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="月节省金额" :value="reportData.sections.treatment_effect.total_cost_savings_monthly" :precision="2" prefix="¥" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="年化节省金额" :value="reportData.sections.treatment_effect.total_cost_savings_annual" :precision="2" prefix="¥" value-style="color: #67C23A" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="平均效果评分" :value="reportData.sections.treatment_effect.avg_effectiveness_score" :precision="1" suffix="★" />
          </el-col>
          <el-col :span="4">
            <el-statistic title="平均ROI" :value="reportData.sections.treatment_effect.avg_roi" :precision="1" suffix="%" />
          </el-col>
        </el-row>
      </el-card>

      <!-- 小区排名 -->
      <el-card>
        <template #header>
          <span>{{ reportData.sections.community_ranking.title }}</span>
        </template>
        <el-table :data="reportData.sections.community_ranking.rankings" stripe>
          <el-table-column type="index" label="排名" width="80" align="center">
            <template #default="{ $index }">
              <el-tag v-if="$index < 3" :type="$index === 0 ? 'danger' : ($index === 1 ? 'warning' : '')" size="small">
                {{ $index + 1 }}
              </el-tag>
              <span v-else>{{ $index + 1 }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="community_name" label="小区名称" />
          <el-table-column prop="total_consumption" label="总用电量 (kWh)" align="right">
            <template #default="{ row }">
              {{ formatNumber(row.total_consumption) }}
            </template>
          </el-table-column>
          <el-table-column prop="total_amount" label="总电费 (元)" align="right">
            <template #default="{ row }">
              {{ formatMoney(row.total_amount) }}
            </template>
          </el-table-column>
          <el-table-column prop="consumption_per_sqm" label="单位面积用电量 (kWh/㎡)" align="right">
            <template #default="{ row }">
              {{ row.consumption_per_sqm.toFixed(4) }}
            </template>
          </el-table-column>
          <el-table-column prop="cost_per_sqm" label="单位面积电费 (元/㎡)" align="right">
            <template #default="{ row }">
              <span :class="{ 'high-cost': row.cost_per_sqm > avgCostPerSqm }">
                {{ row.cost_per_sqm.toFixed(4) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <!-- 空状态 -->
    <el-empty v-else description="请选择筛选条件并生成报表" />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { Refresh, Download, Calendar } from '@element-plus/icons-vue'

const API_BASE_URL = 'http://127.0.0.1:5000/api'

// 数据
const loading = ref(false)
const communities = ref([])
const reportData = ref(null)

const filters = reactive({
  community_id: null,
  dateRange: []
})

// 计算平均单位面积成本
const avgCostPerSqm = computed(() => {
  if (!reportData.value?.sections?.community_ranking?.rankings) return 0
  const rankings = reportData.value.sections.community_ranking.rankings
  if (rankings.length === 0) return 0
  return rankings.reduce((sum, r) => sum + r.cost_per_sqm, 0) / rankings.length
})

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

// 生成报表
const generateReport = async () => {
  loading.value = true
  try {
    const params = {}
    if (filters.community_id) {
      params.community_id = filters.community_id
    }
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.start_date = formatDate(filters.dateRange[0])
      params.end_date = formatDate(filters.dateRange[1])
    }

    console.log('生成报表参数:', params)
    const response = await axios.get(`${API_BASE_URL}/report/summary`, { params })
    console.log('报表响应:', response.data)

    if (response.data.success) {
      reportData.value = response.data.data
      ElMessage.success('报表生成成功')
    } else {
      ElMessage.error(response.data.message || '生成报表失败')
    }
  } catch (error) {
    console.error('生成报表错误:', error)
    const errorMsg = error.response?.data?.message || error.message || '生成报表失败'
    ElMessage.error(errorMsg)
  } finally {
    loading.value = false
  }
}

// 导出Excel
const exportExcel = async () => {
  try {
    const params = {}
    if (filters.community_id) {
      params.community_id = filters.community_id
    }
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.start_date = formatDate(filters.dateRange[0])
      params.end_date = formatDate(filters.dateRange[1])
    }

    const response = await axios.get(`${API_BASE_URL}/report/export/excel`, {
      params,
      responseType: 'blob'
    })

    // 创建下载链接
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `电耗分析报表_${new Date().toISOString().slice(0, 10)}.xlsx`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    ElMessage.success('导出成功')
  } catch (error) {
    ElMessage.error('导出失败')
    console.error(error)
  }
}

// 导出电表月度汇总
const exportMonthlyFeeSummary = async () => {
  if (!filters.community_id) {
    ElMessage.warning('请先选择小区')
    return
  }

  try {
    const params = {
      community_id: filters.community_id
    }
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.start_date = formatDate(filters.dateRange[0])
      params.end_date = formatDate(filters.dateRange[1])
    }

    const response = await axios.get(`${API_BASE_URL}/analysis/export/community-monthly-report`, {
      params,
      responseType: 'blob'
    })

    const communityName = communities.value.find(c => c.id === filters.community_id)?.name || '小区'
    
    // 创建下载链接
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `${communityName}_月度电费汇总_${new Date().toISOString().slice(0, 10)}.xlsx`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    ElMessage.success('月度汇总表导出成功')
  } catch (error) {
    ElMessage.error('导出失败')
    console.error(error)
  }
}

// 辅助函数
const formatDate = (date) => {
  if (!date) return ''
  const d = new Date(date)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const formatMoney = (value) => {
  if (!value) return '¥0.00'
  return `¥${value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

const formatNumber = (value) => {
  if (!value) return '0'
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

const getStatusTagType = (status) => {
  const map = {
    pending: 'info',
    processing: 'warning',
    resolved: 'success',
    closed: ''
  }
  return map[status] || 'info'
}

const getStatusLabel = (status) => {
  const map = {
    pending: '待处理',
    processing: '处理中',
    resolved: '已解决',
    closed: '已关闭'
  }
  return map[status] || status
}

onMounted(() => {
  loadCommunities()
})
</script>

<style scoped>
.report-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  font-size: 24px;
  color: #303133;
}

.page-header .subtitle {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.report-header {
  text-align: center;
  padding: 20px 0;
}

.report-header h3 {
  margin: 0 0 16px 0;
  font-size: 24px;
  color: #303133;
}

.report-header p {
  margin: 4px 0;
  color: #909399;
}

.summary-item {
  text-align: center;
}

.summary-item .label {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.summary-item .value {
  font-size: 18px;
  font-weight: bold;
  color: #303133;
}

.summary-item .value.success {
  color: #67C23A;
}

.summary-item .value.warning {
  color: #E6A23C;
}

.status-breakdown {
  margin-top: 16px;
}

.status-breakdown h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #606266;
}

.high-cost {
  color: #F56C6C;
  font-weight: bold;
}
</style>
