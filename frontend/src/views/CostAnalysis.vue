<template>
  <div class="cost-analysis">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>成本溯源分析</h2>
      <p class="subtitle">按电表类型分析电费成本构成，区分可回收与不可回收成本</p>
    </div>

    <!-- 可回收性说明 -->
    <el-card shadow="never" class="info-card" style="margin-bottom: 20px">
      <el-collapse v-model="showRecoverableInfo">
        <el-collapse-item title="可回收性判断说明" name="info">
          <div class="recoverable-info">
            <el-row :gutter="20">
              <el-col :span="12">
                <div class="info-section recoverable">
                  <h4><el-icon><CircleCheck /></el-icon> 可回收成本</h4>
                  <p class="info-desc">指可以通过向用户收费来回收的电费支出</p>
                  <ul>
                    <li><el-tag type="success" size="small">充电桩</el-tag> - 向车主收取充电服务费</li>
                  </ul>
                </div>
              </el-col>
              <el-col :span="12">
                <div class="info-section non-recoverable">
                  <h4><el-icon><Warning /></el-icon> 不可回收成本</h4>
                  <p class="info-desc">指物业需要自行承担的公共用电支出</p>
                  <ul>
                    <li><el-tag type="warning" size="small">公共照明</el-tag> - 公共区域照明用电</li>
                    <li><el-tag type="warning" size="small">电梯</el-tag> - 电梯运行用电</li>
                    <li><el-tag type="warning" size="small">水泵</el-tag> - 供水设备用电</li>
                    <li><el-tag type="warning" size="small">消防设备</el-tag> - 消防系统用电</li>
                    <li><el-tag type="warning" size="small">配电设备</el-tag> - 配电损耗</li>
                    <li><el-tag type="warning" size="small">空调</el-tag> - 公共区域空调</li>
                    <li><el-tag type="warning" size="small">其他</el-tag> - 其他公共用电</li>
                  </ul>
                </div>
              </el-col>
            </el-row>
            <el-alert
              type="info"
              :closable="false"
              style="margin-top: 12px"
            >
              <template #title>
                <span>提示：可回收率 = 可回收成本 / 总成本 × 100%。提高可回收率可以降低物业的净电费负担。</span>
              </template>
            </el-alert>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <!-- 筛选条件 -->
    <el-card shadow="never" style="margin-bottom: 20px">
      <el-form :inline="true">
        <el-form-item label="小区">
          <el-select v-model="filters.community_id" placeholder="全部小区" clearable style="width: 200px" @change="loadData">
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
            @change="loadData"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 汇总卡片 -->
    <el-row :gutter="20" style="margin-bottom: 20px">
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card total">
          <div class="card-content">
            <div class="card-icon">
              <el-icon :size="36"><Money /></el-icon>
            </div>
            <div class="card-info">
              <div class="card-value">{{ formatMoney(summary.total_amount) }}</div>
              <div class="card-label">总电费支出</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card recoverable">
          <div class="card-content">
            <div class="card-icon">
              <el-icon :size="36"><CircleCheck /></el-icon>
            </div>
            <div class="card-info">
              <div class="card-value">{{ formatMoney(summary.recoverable_amount) }}</div>
              <div class="card-label">可回收成本</div>
              <div class="card-sub">{{ summary.recovery_rate }}%</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card non-recoverable">
          <div class="card-content">
            <div class="card-icon">
              <el-icon :size="36"><Warning /></el-icon>
            </div>
            <div class="card-info">
              <div class="card-value">{{ formatMoney(summary.non_recoverable_amount) }}</div>
              <div class="card-label">不可回收成本</div>
              <div class="card-sub">{{ (100 - summary.recovery_rate).toFixed(1) }}%</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card consumption">
          <div class="card-content">
            <div class="card-icon">
              <el-icon :size="36"><Lightning /></el-icon>
            </div>
            <div class="card-info">
              <div class="card-value">{{ formatNumber(summary.total_consumption) }}</div>
              <div class="card-label">总用电量 (kWh)</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区域 -->
    <el-row :gutter="20" style="margin-bottom: 20px">
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>成本构成分布</span>
          </template>
          <div ref="pieChartRef" style="height: 350px"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>可回收性分析</span>
          </template>
          <div ref="recoverableChartRef" style="height: 350px"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 成本趋势 -->
    <el-card style="margin-bottom: 20px">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>成本趋势分析</span>
          <el-radio-group v-model="trendViewMode" size="small" @change="renderTrendChart">
            <el-radio-button label="amount">金额</el-radio-button>
            <el-radio-button label="consumption">用电量</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <div ref="trendChartRef" style="height: 400px"></div>
    </el-card>

    <!-- 明细表格 -->
    <el-card>
      <template #header>
        <span>成本明细</span>
      </template>
      <el-table :data="breakdown" stripe border style="width: 100%">
        <el-table-column prop="meter_type" label="电表类型" width="120">
          <template #default="{ row }">
            <el-tag :type="getCategoryTagType(row.category)" size="small">
              {{ row.meter_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="用途说明" width="150" />
        <el-table-column prop="meter_count" label="电表数量" width="100" align="center" />
        <el-table-column prop="consumption" label="用电量 (kWh)" width="140" align="right">
          <template #default="{ row }">
            {{ formatNumber(row.consumption) }}
          </template>
        </el-table-column>
        <el-table-column prop="consumption_percent" label="用电占比" width="120" align="center">
          <template #default="{ row }">
            <el-progress
              :percentage="row.consumption_percent"
              :stroke-width="10"
              :show-text="true"
              :format="() => `${row.consumption_percent}%`"
            />
          </template>
        </el-table-column>
        <el-table-column prop="amount" label="电费金额 (元)" width="140" align="right">
          <template #default="{ row }">
            {{ formatMoney(row.amount) }}
          </template>
        </el-table-column>
        <el-table-column prop="amount_percent" label="金额占比" width="120" align="center">
          <template #default="{ row }">
            <el-progress
              :percentage="row.amount_percent"
              :stroke-width="10"
              :color="row.recoverable ? '#67C23A' : '#E6A23C'"
              :show-text="true"
              :format="() => `${row.amount_percent}%`"
            />
          </template>
        </el-table-column>
        <el-table-column prop="recoverable" label="可回收" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.recoverable ? 'success' : 'warning'" size="small">
              {{ row.recoverable ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import * as echarts from 'echarts'
import { Money, CircleCheck, Warning, Lightning } from '@element-plus/icons-vue'

const API_BASE_URL = 'http://127.0.0.1:5000/api'

// 数据
const communities = ref([])
const breakdown = ref([])
const trendData = ref(null)
const trendViewMode = ref('amount')
const showRecoverableInfo = ref(['info'])

const summary = reactive({
  total_amount: 0,
  total_consumption: 0,
  recoverable_amount: 0,
  non_recoverable_amount: 0,
  recovery_rate: 0
})

const filters = reactive({
  community_id: null,
  dateRange: []
})

// 图表引用
const pieChartRef = ref(null)
const recoverableChartRef = ref(null)
const trendChartRef = ref(null)
let pieChart = null
let recoverableChart = null
let trendChart = null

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

// 加载数据
const loadData = async () => {
  await Promise.all([
    loadBreakdown(),
    loadTrend()
  ])
}

// 加载成本构成
const loadBreakdown = async () => {
  try {
    const params = {}
    if (filters.community_id) {
      params.community_id = filters.community_id
    }
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.start_date = formatDate(filters.dateRange[0])
      params.end_date = formatDate(filters.dateRange[1])
    }

    const response = await axios.get(`${API_BASE_URL}/cost-analysis/breakdown`, { params })
    if (response.data.success) {
      breakdown.value = response.data.data.breakdown
      Object.assign(summary, response.data.data.summary)
      await nextTick()
      renderPieChart()
      renderRecoverableChart()
    }
  } catch (error) {
    ElMessage.error('加载成本数据失败')
    console.error(error)
  }
}

// 加载趋势数据
const loadTrend = async () => {
  try {
    const params = { months: 12 }
    if (filters.community_id) {
      params.community_id = filters.community_id
    }

    const response = await axios.get(`${API_BASE_URL}/cost-analysis/trend`, { params })
    if (response.data.success) {
      trendData.value = response.data.data
      await nextTick()
      renderTrendChart()
    }
  } catch (error) {
    console.error('加载趋势数据失败:', error)
  }
}

// 渲染饼图
const renderPieChart = () => {
  if (!pieChartRef.value) return

  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }

  const data = breakdown.value.map(item => ({
    name: item.meter_type,
    value: item.amount
  }))

  const option = {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: ¥{c} ({d}%)'
    },
    legend: {
      orient: 'vertical',
      right: 10,
      top: 'center'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['40%', '50%'],
      avoidLabelOverlap: false,
      itemStyle: {
        borderRadius: 10,
        borderColor: '#fff',
        borderWidth: 2
      },
      label: {
        show: false,
        position: 'center'
      },
      emphasis: {
        label: {
          show: true,
          fontSize: 16,
          fontWeight: 'bold',
          formatter: '{b}\n¥{c}'
        }
      },
      labelLine: {
        show: false
      },
      data: data
    }]
  }

  pieChart.setOption(option)
}

// 渲染可回收性分析图
const renderRecoverableChart = () => {
  if (!recoverableChartRef.value) return

  if (!recoverableChart) {
    recoverableChart = echarts.init(recoverableChartRef.value)
  }

  const recoverableData = breakdown.value.filter(item => item.recoverable)
  const nonRecoverableData = breakdown.value.filter(item => !item.recoverable)

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: ['可回收', '不可回收']
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'value',
      axisLabel: {
        formatter: '¥{value}'
      }
    },
    yAxis: {
      type: 'category',
      data: ['成本构成']
    },
    series: [
      {
        name: '可回收',
        type: 'bar',
        stack: 'total',
        label: {
          show: true,
          formatter: (params) => `¥${params.value.toFixed(0)}`
        },
        emphasis: { focus: 'series' },
        data: [summary.recoverable_amount],
        itemStyle: { color: '#67C23A' }
      },
      {
        name: '不可回收',
        type: 'bar',
        stack: 'total',
        label: {
          show: true,
          formatter: (params) => `¥${params.value.toFixed(0)}`
        },
        emphasis: { focus: 'series' },
        data: [summary.non_recoverable_amount],
        itemStyle: { color: '#E6A23C' }
      }
    ]
  }

  recoverableChart.setOption(option)
}

// 渲染趋势图
const renderTrendChart = () => {
  if (!trendChartRef.value || !trendData.value) return

  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }

  const { months, series, monthly_totals } = trendData.value
  const valueKey = trendViewMode.value === 'amount' ? 'amount' : 'consumption'
  const unit = trendViewMode.value === 'amount' ? '元' : 'kWh'

  // 构建堆叠柱状图数据
  const chartSeries = series.map(s => ({
    name: s.name,
    type: 'bar',
    stack: 'total',
    emphasis: { focus: 'series' },
    data: s.data.map(d => d[valueKey])
  }))

  // 添加净负担折线
  if (trendViewMode.value === 'amount') {
    chartSeries.push({
      name: '净负担',
      type: 'line',
      yAxisIndex: 1,
      data: monthly_totals.map(m => m.net_burden),
      itemStyle: { color: '#F56C6C' },
      lineStyle: { width: 3 }
    })
  }

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: [...series.map(s => s.name), ...(trendViewMode.value === 'amount' ? ['净负担'] : [])]
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: months
    },
    yAxis: [
      {
        type: 'value',
        name: unit,
        axisLabel: {
          formatter: trendViewMode.value === 'amount' ? '¥{value}' : '{value}'
        }
      },
      ...(trendViewMode.value === 'amount' ? [{
        type: 'value',
        name: '净负担',
        axisLabel: {
          formatter: '¥{value}'
        }
      }] : [])
    ],
    series: chartSeries
  }

  trendChart.setOption(option, true)
}

// 重置筛选
const resetFilters = () => {
  filters.community_id = null
  filters.dateRange = []
  loadData()
}

// 辅助函数
const formatMoney = (value) => {
  if (!value) return '¥0.00'
  return `¥${value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

const formatNumber = (value) => {
  if (!value) return '0'
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

const formatDate = (date) => {
  if (!date) return ''
  const d = new Date(date)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const getCategoryTagType = (category) => {
  const map = {
    public: '',
    service: 'success',
    comfort: 'warning',
    other: 'info'
  }
  return map[category] || 'info'
}

// 窗口大小变化时重绘图表
const handleResize = () => {
  pieChart?.resize()
  recoverableChart?.resize()
  trendChart?.resize()
}

onMounted(() => {
  loadCommunities()
  loadData()
  window.addEventListener('resize', handleResize)
})
</script>

<style scoped>
.cost-analysis {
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

.summary-card {
  cursor: default;
}

.card-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.card-icon {
  width: 60px;
  height: 60px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
}

.summary-card.total .card-icon {
  background: linear-gradient(135deg, #409EFF, #66b1ff);
}

.summary-card.recoverable .card-icon {
  background: linear-gradient(135deg, #67C23A, #85ce61);
}

.summary-card.non-recoverable .card-icon {
  background: linear-gradient(135deg, #E6A23C, #ebb563);
}

.summary-card.consumption .card-icon {
  background: linear-gradient(135deg, #909399, #a6a9ad);
}

.card-info {
  flex: 1;
}

.card-value {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
}

.card-label {
  font-size: 14px;
  color: #909399;
  margin-top: 4px;
}

.card-sub {
  font-size: 12px;
  color: #67C23A;
  margin-top: 2px;
}

.summary-card.non-recoverable .card-sub {
  color: #E6A23C;
}

/* 可回收性说明样式 */
.info-card :deep(.el-collapse-item__header) {
  font-weight: bold;
  color: #409EFF;
}

.recoverable-info {
  padding: 10px 0;
}

.info-section {
  padding: 15px;
  border-radius: 8px;
  background: #f5f7fa;
}

.info-section.recoverable {
  border-left: 4px solid #67C23A;
}

.info-section.non-recoverable {
  border-left: 4px solid #E6A23C;
}

.info-section h4 {
  margin: 0 0 10px 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.info-section.recoverable h4 {
  color: #67C23A;
}

.info-section.non-recoverable h4 {
  color: #E6A23C;
}

.info-section .info-desc {
  margin: 0 0 10px 0;
  font-size: 13px;
  color: #606266;
}

.info-section ul {
  margin: 0;
  padding-left: 20px;
}

.info-section li {
  margin-bottom: 6px;
  font-size: 13px;
  color: #606266;
}
</style>
