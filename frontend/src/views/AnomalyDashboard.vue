<template>
  <div class="anomaly-dashboard">
    <el-card shadow="hover" class="header-card">
      <h2>异常电表仪表盘</h2>
      <p class="description">一站式查看所有异常电表，快速定位问题，提升管理效率</p>
    </el-card>

    <!-- 筛选条件 -->
    <el-card shadow="hover" class="filter-card">
      <el-form :inline="true" :model="filterForm">
        <el-form-item label="小区">
          <el-select
            v-model="filterForm.community_id"
            placeholder="全部小区"
            clearable
            style="width: 200px"
          >
            <el-option
              v-for="community in communities"
              :key="community.id"
              :label="community.name"
              :value="community.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="filterForm.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            clearable
          />
        </el-form-item>
        <el-form-item label="异常等级">
          <el-select
            v-model="filterForm.anomaly_level"
            placeholder="全部等级"
            clearable
            style="width: 150px"
          >
            <el-option label="严重" value="severe" />
            <el-option label="中度" value="moderate" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData" :loading="loading">
            <el-icon><Search /></el-icon>
            查询
          </el-button>
          <el-button @click="resetFilter">
            <el-icon><RefreshRight /></el-icon>
            重置
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 统计卡片 -->
    <el-row :gutter="20" v-if="statistics">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon anomaly-icon">
            <el-icon><Warning /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">异常电表数</div>
            <div class="stat-value">
              {{ statistics.anomaly_meters }} / {{ statistics.total_meters }}
            </div>
            <div class="stat-rate" :class="getRateClass(statistics.anomaly_rate)">
              异常率: {{ statistics.anomaly_rate }}%
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon consumption-icon">
            <el-icon><Odometer /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">异常用电量</div>
            <div class="stat-value">{{ formatNumber(statistics.anomaly_consumption) }}</div>
            <div class="stat-rate" :class="getRateClass(statistics.anomaly_consumption_rate)">
              占比: {{ statistics.anomaly_consumption_rate }}%
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon amount-icon">
            <el-icon><Money /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">异常电费</div>
            <div class="stat-value">{{ formatNumber(statistics.anomaly_amount) }}</div>
            <div class="stat-rate" :class="getRateClass(statistics.anomaly_amount_rate)">
              占比: {{ statistics.anomaly_amount_rate }}%
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon total-icon">
            <el-icon><DataAnalysis /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">总电费</div>
            <div class="stat-value">{{ formatNumber(statistics.total_amount) }}</div>
            <div class="stat-unit">元</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 异常电表列表 -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="card-header">
          <span>异常电表列表</span>
          <div>
            <el-button type="primary" size="small" @click="exportData">
              <el-icon><Download /></el-icon>
              导出清单
            </el-button>
          </div>
        </div>
      </template>

      <el-table
        :data="anomalyMeters"
        stripe
        border
        v-loading="loading"
        style="width: 100%"
        :default-sort="{ prop: 'anomaly_count', order: 'descending' }"
      >
        <el-table-column type="index" label="#" width="60" align="center" />
        <el-table-column prop="meter_no" label="电表编号" width="120" fixed>
          <template #default="scope">
            <el-link type="primary" @click="viewMeterDetail(scope.row)">
              {{ scope.row.meter_no }}
            </el-link>
          </template>
        </el-table-column>
        <el-table-column prop="meter_type" label="电表类型" width="120" />
        <el-table-column prop="location" label="位置" width="150" show-overflow-tooltip />
        <el-table-column prop="community_name" label="所属小区" width="120" />
        <el-table-column prop="anomaly_count" label="异常次数" width="100" align="center" sortable>
          <template #default="scope">
            <el-tag :type="scope.row.anomaly_count > 5 ? 'danger' : 'warning'" size="small">
              {{ scope.row.anomaly_count }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="latest_anomaly_level" label="最近异常等级" width="120" align="center">
          <template #default="scope">
            <el-tag
              :type="scope.row.latest_anomaly_level === 'severe' ? 'danger' : 'warning'"
              size="small"
            >
              {{ scope.row.latest_anomaly_level === 'severe' ? '严重' : '中度' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="latest_anomaly_date" label="最近异常时间" width="120" />
        <el-table-column prop="latest_anomaly_consumption" label="最近异常值(kWh)" width="140" align="right">
          <template #default="scope">{{ formatNumber(scope.row.latest_anomaly_consumption) }}</template>
        </el-table-column>
        <el-table-column prop="latest_anomaly_z_score" label="Z-Score" width="100" align="right">
          <template #default="scope">
            <span :class="getZScoreClass(scope.row.latest_anomaly_z_score)">
              {{ scope.row.latest_anomaly_z_score }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="主要原因" width="150" show-overflow-tooltip>
          <template #default="scope">
            <el-tag
              v-if="scope.row.anomalies && scope.row.anomalies.length && scope.row.anomalies[scope.row.anomalies.length - 1].primary_reason"
              :type="getReasonTagType(scope.row.anomalies[scope.row.anomalies.length - 1].reasons[0].type)"
              size="small"
            >
              {{ scope.row.anomalies[scope.row.anomalies.length - 1].primary_reason }}
            </el-tag>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="total_consumption" label="总用电量(kWh)" width="130" align="right">
          <template #default="scope">{{ formatNumber(scope.row.total_consumption) }}</template>
        </el-table-column>
        <el-table-column prop="total_amount" label="总电费(元)" width="120" align="right">
          <template #default="scope">{{ formatNumber(scope.row.total_amount) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="scope">
            <el-button type="primary" link size="small" @click="viewAnomalyDetail(scope.row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 异常趋势图 -->
    <el-card shadow="hover" class="chart-card">
      <template #header>
        <span>月度异常趋势</span>
      </template>
      <div ref="trendChart" style="width: 100%; height: 400px"></div>
    </el-card>

    <!-- 异常详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="异常详情"
      width="900px"
    >
      <div v-if="selectedMeter">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="电表编号">{{ selectedMeter.meter_no }}</el-descriptions-item>
          <el-descriptions-item label="电表类型">{{ selectedMeter.meter_type }}</el-descriptions-item>
          <el-descriptions-item label="位置">{{ selectedMeter.location }}</el-descriptions-item>
          <el-descriptions-item label="所属小区">{{ selectedMeter.community_name }}</el-descriptions-item>
          <el-descriptions-item label="异常次数">{{ selectedMeter.anomaly_count }}</el-descriptions-item>
          <el-descriptions-item label="总用电量">{{ formatNumber(selectedMeter.total_consumption) }} kWh</el-descriptions-item>
          <el-descriptions-item label="总电费">{{ formatNumber(selectedMeter.total_amount) }} 元</el-descriptions-item>
          <el-descriptions-item label="异常用电量">{{ formatNumber(selectedMeter.anomaly_consumption) }} kWh</el-descriptions-item>
        </el-descriptions>

        <el-divider>异常记录</el-divider>

        <el-table :data="selectedMeter.anomalies" border style="width: 100%">
          <el-table-column type="index" label="#" width="60" align="center" />
          <el-table-column prop="date" label="日期" width="120" />
          <el-table-column prop="consumption" label="用电量(kWh)" align="right" width="130">
            <template #default="scope">{{ formatNumber(scope.row.consumption) }}</template>
          </el-table-column>
          <el-table-column prop="z_score" label="Z-Score" width="100" align="right">
            <template #default="scope">
              <span :class="getZScoreClass(scope.row.z_score)">
                {{ scope.row.z_score }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="level" label="异常等级" width="100" align="center">
            <template #default="scope">
              <el-tag :type="scope.row.level === 'severe' ? 'danger' : 'warning'" size="small">
                {{ scope.row.level === 'severe' ? '严重' : '中度' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="异常原因" min-width="300">
            <template #default="scope">
              <div v-if="scope.row.reasons && scope.row.reasons.length">
                <el-tag
                  v-for="(reason, idx) in scope.row.reasons"
                  :key="idx"
                  :type="getReasonTagType(reason.type)"
                  size="small"
                  style="margin-right: 8px; margin-bottom: 4px"
                >
                  {{ reason.reason }}
                </el-tag>
                <div class="reason-description">
                  {{ scope.row.reasons[0].description }}
                </div>
              </div>
              <span v-else class="text-muted">-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" align="center">
            <template #default="scope">
              <el-button type="success" size="small" @click="createTreatment(scope.row)">
                创建处理记录
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, RefreshRight, Warning, Odometer, Money, DataAnalysis, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import analysisApi from '../api/analysis'
import communityApi from '../api/community'

// Router
const router = useRouter()

// 数据
const loading = ref(false)
const communities = ref([])
const statistics = ref(null)
const anomalyMeters = ref([])
const monthlyTrend = ref([])
const detailDialogVisible = ref(false)
const selectedMeter = ref(null)

// 筛选条件
const filterForm = ref({
  community_id: null,
  dateRange: null,
  anomaly_level: null
})

// 图表实例
const trendChart = ref(null)
let trendChartInstance = null

// 加载小区列表
const loadCommunities = async () => {
  const result = await communityApi.list({ page_size: 200 })
  if (result.success) {
    communities.value = result.data
  }
}

// 加载数据
const loadData = async () => {
  loading.value = true
  try {
    const params = {}

    if (filterForm.value.community_id) {
      params.community_id = filterForm.value.community_id
    }

    if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
      params.start_date = filterForm.value.dateRange[0]
      params.end_date = filterForm.value.dateRange[1]
    }

    if (filterForm.value.anomaly_level) {
      params.anomaly_level = filterForm.value.anomaly_level
    }

    const result = await analysisApi.getAnomaliesOverview(params)

    if (result.success) {
      statistics.value = result.statistics
      anomalyMeters.value = result.anomaly_meters
      monthlyTrend.value = result.monthly_trend

      // 渲染图表
      nextTick(() => {
        renderTrendChart()
      })
    } else {
      ElMessage.warning(result.message || '加载失败')
    }
  } catch (error) {
    console.error('加载数据失败:', error)
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

// 重置筛选
const resetFilter = () => {
  filterForm.value = {
    community_id: null,
    dateRange: null,
    anomaly_level: null
  }
  loadData()
}

// 渲染趋势图表
const renderTrendChart = () => {
  if (!monthlyTrend.value.length) return

  if (!trendChartInstance) {
    trendChartInstance = echarts.init(trendChart.value)
  }

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'line' }
    },
    xAxis: {
      type: 'category',
      data: monthlyTrend.value.map(m => m.month),
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: {
      type: 'value',
      name: '异常电表数量'
    },
    series: [{
      name: '异常电表数',
      type: 'line',
      data: monthlyTrend.value.map(m => m.count),
      smooth: true,
      itemStyle: {
        color: '#F56C6C'
      },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(245, 108, 108, 0.3)' },
          { offset: 1, color: 'rgba(245, 108, 108, 0.1)' }
        ])
      }
    }]
  }

  trendChartInstance.setOption(option)
}

// 查看电表详情
const viewMeterDetail = (row) => {
  // 跳转到电表分析页面
  ElMessage.info(`查看电表 ${row.meter_no} 的详细分析`)
}

// 查看异常详情
const viewAnomalyDetail = (row) => {
  selectedMeter.value = row
  detailDialogVisible.value = true
}

// 创建处理记录
const createTreatment = (anomalyRow) => {
  // 准备异常数据
  const treatmentData = {
    meter_id: selectedMeter.value.meter_id,
    meter_no: selectedMeter.value.meter_no,
    meter_type: selectedMeter.value.meter_type,
    location: selectedMeter.value.location,
    anomaly_date: anomalyRow.date,
    anomaly_consumption: anomalyRow.consumption,
    anomaly_z_score: anomalyRow.z_score,
    anomaly_level: anomalyRow.level,
    anomaly_reasons: anomalyRow.reasons || []
  }

  // 自动生成异常类型
  let anomaly_type = 'continuous_high'
  if (anomalyRow.reasons && anomalyRow.reasons.length > 0) {
    const firstReason = anomalyRow.reasons[0]
    if (firstReason.type === 'sudden_increase') {
      anomaly_type = 'sudden_increase'
    } else if (firstReason.type === 'extreme_value') {
      anomaly_type = 'extreme_value'
    }
  }
  treatmentData.anomaly_type = anomaly_type

  // 自动生成异常描述
  let description = `电表${selectedMeter.value.meter_no}在${anomalyRow.date}发生异常`
  if (anomalyRow.reasons && anomalyRow.reasons.length > 0) {
    const reasons = anomalyRow.reasons.map(r => r.reason).join('、')
    description += `，原因：${reasons}。`
    description += anomalyRow.reasons[0].description || ''
  }
  treatmentData.anomaly_description = description

  // 自动设置优先级
  const priority = anomalyRow.level === 'severe' ? 'high' : 'normal'
  treatmentData.priority = priority

  // 跳转到异常处理工作台并传递数据
  router.push({
    path: '/anomaly-treatment',
    query: {
      action: 'create',
      data: JSON.stringify(treatmentData)
    }
  })

  ElMessage.success('即将跳转到异常处理工作台')
}

// 导出数据
const exportData = async () => {
  try {
    const params = {}

    if (filterForm.value.community_id) {
      params.community_id = filterForm.value.community_id
    }

    if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
      params.start_date = filterForm.value.dateRange[0]
      params.end_date = filterForm.value.dateRange[1]
    }

    if (filterForm.value.anomaly_level) {
      params.anomaly_level = filterForm.value.anomaly_level
    }

    const blob = await analysisApi.exportAnomalyList(params)

    // 创建下载链接
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `异常电表清单_${new Date().toLocaleDateString().replace(/\//g, '')}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    ElMessage.success('导出成功')
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败')
  }
}

// 格式化数字
const formatNumber = (num) => {
  if (num === null || num === undefined) return '-'
  return Number(num).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 获取比率样式类
const getRateClass = (rate) => {
  if (rate > 30) return 'rate-danger'
  if (rate > 15) return 'rate-warning'
  return 'rate-normal'
}

// 获取 Z-Score 样式类
const getZScoreClass = (score) => {
  if (score > 3) return 'z-score-severe'
  if (score > 2) return 'z-score-moderate'
  return 'z-score-normal'
}

// 获取原因标签类型
const getReasonTagType = (type) => {
  const typeMap = {
    'continuous_high': 'danger',
    'sudden_increase': 'danger',
    'extreme_value': 'danger',
    'seasonal': 'warning',
    'pattern_change': 'warning',
    'unknown': 'info'
  }
  return typeMap[type] || 'info'
}

// 组件挂载
onMounted(() => {
  loadCommunities()
  loadData()

  // 窗口大小变化时重新渲染图表
  window.addEventListener('resize', () => {
    trendChartInstance?.resize()
  })
})
</script>

<style scoped>
.anomaly-dashboard {
  padding: 20px;
}

.header-card {
  margin-bottom: 20px;
}

.header-card h2 {
  margin: 0 0 10px 0;
  color: #303133;
}

.description {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.filter-card {
  margin-bottom: 20px;
}

.stat-card {
  margin-bottom: 20px;
  cursor: pointer;
  transition: all 0.3s;
}

.stat-card:hover {
  transform: translateY(-5px);
}

.stat-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  padding: 20px;
}

.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  margin-right: 20px;
}

.anomaly-icon {
  background: linear-gradient(135deg, #f56c6c 0%, #f89898 100%);
  color: white;
}

.consumption-icon {
  background: linear-gradient(135deg, #409EFF 0%, #73b3ff 100%);
  color: white;
}

.amount-icon {
  background: linear-gradient(135deg, #E6A23C 0%, #f0c78a 100%);
  color: white;
}

.total-icon {
  background: linear-gradient(135deg, #67C23A 0%, #95d475 100%);
  color: white;
}

.stat-content {
  flex: 1;
}

.stat-title {
  font-size: 14px;
  color: #909399;
  margin-bottom: 8px;
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 5px;
}

.stat-rate {
  font-size: 12px;
}

.rate-danger {
  color: #F56C6C;
}

.rate-warning {
  color: #E6A23C;
}

.rate-normal {
  color: #67C23A;
}

.stat-unit {
  font-size: 12px;
  color: #606266;
}

.table-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-card {
  margin-bottom: 20px;
}

.z-score-severe {
  color: #F56C6C;
  font-weight: bold;
}

.z-score-moderate {
  color: #E6A23C;
  font-weight: bold;
}

.z-score-normal {
  color: #67C23A;
}

.reason-description {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}

.text-muted {
  color: #C0C4CC;
}
</style>
