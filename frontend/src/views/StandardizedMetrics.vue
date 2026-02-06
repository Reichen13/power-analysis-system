<template>
  <div class="standardized-metrics">
    <el-card shadow="hover" class="header-card">
      <h2>第四层分析 - 标准化指标</h2>
      <p class="description">通过标准化指标进行跨小区横向对比，评估各小区的用电效率</p>
    </el-card>

    <!-- 筛选条件 -->
    <el-card shadow="hover" class="filter-card">
      <el-form :inline="true" :model="filterForm">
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
        <el-form-item label="小区选择">
          <el-select
            v-model="filterForm.community_ids"
            multiple
            placeholder="全部小区"
            clearable
            style="width: 300px"
          >
            <el-option
              v-for="community in communities"
              :key="community.id"
              :label="community.name"
              :value="community.id"
            />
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

    <!-- 整体统计卡片 -->
    <el-row :gutter="20" v-if="overallStats">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-title">小区总数</div>
          <div class="stat-value">{{ overallStats.total_communities }}</div>
          <div class="stat-unit">个</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-title">总管理面积</div>
          <div class="stat-value">{{ formatNumber(overallStats.total_area) }}</div>
          <div class="stat-unit">㎡</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-title">平均单位面积用电量</div>
          <div class="stat-value">{{ formatNumber(overallStats.avg_consumption_per_sqm) }}</div>
          <div class="stat-unit">kWh/㎡</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-title">平均单位面积电费</div>
          <div class="stat-value">{{ formatNumber(overallStats.avg_amount_per_sqm) }}</div>
          <div class="stat-unit">元/㎡</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 小区对比表格 -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="card-header">
          <span>小区标准化指标对比</span>
          <el-button type="primary" size="small" @click="exportData">
            <el-icon><Download /></el-icon>
            导出数据
          </el-button>
        </div>
      </template>

      <el-table
        :data="communityMetrics"
        stripe
        border
        v-loading="loading"
        style="width: 100%"
      >
        <el-table-column prop="rank_by_amount_per_sqm" label="排名" width="80" align="center">
          <template #default="scope">
            <el-tag
              :type="scope.row.rank_by_amount_per_sqm === 1 ? 'danger' :
                     scope.row.rank_by_amount_per_sqm === 2 ? 'warning' :
                     scope.row.rank_by_amount_per_sqm === 3 ? '' : 'info'"
              size="small"
            >
              {{ scope.row.rank_by_amount_per_sqm }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="community_name" label="小区名称" width="150" fixed />
        <el-table-column prop="building_type" label="建筑类型" width="120" />
        <el-table-column prop="area" label="管理面积(㎡)" width="120" align="right">
          <template #default="scope">{{ formatNumber(scope.row.area) }}</template>
        </el-table-column>
        <el-table-column prop="meter_count" label="电表数量" width="100" align="center" />
        <el-table-column prop="total_consumption" label="总用电量(kWh)" width="140" align="right">
          <template #default="scope">{{ formatNumber(scope.row.total_consumption) }}</template>
        </el-table-column>
        <el-table-column prop="total_amount" label="总电费(元)" width="130" align="right">
          <template #default="scope">{{ formatNumber(scope.row.total_amount) }}</template>
        </el-table-column>
        <el-table-column prop="consumption_per_sqm" label="单位面积用电(kWh/㎡)" width="160" align="right">
          <template #default="scope">
            <span :class="getValueClass(scope.row.consumption_per_sqm, 'consumption')">
              {{ formatNumber(scope.row.consumption_per_sqm) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="amount_per_sqm" label="单位面积电费(元/㎡)" width="160" align="right">
          <template #default="scope">
            <span :class="getValueClass(scope.row.amount_per_sqm, 'amount')">
              {{ formatNumber(scope.row.amount_per_sqm) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="amount_per_meter" label="平均电表电费(元)" width="150" align="right">
          <template #default="scope">{{ formatNumber(scope.row.amount_per_meter) }}</template>
        </el-table-column>
        <el-table-column prop="avg_unit_price" label="平均单价(元/kWh)" width="140" align="right">
          <template #default="scope">{{ formatNumber(scope.row.avg_unit_price) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right" align="center">
          <template #default="scope">
            <el-button type="primary" link size="small" @click="viewDetail(scope.row)">
              详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 可视化图表 -->
    <el-row :gutter="20">
      <el-col :span="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <span>单位面积电费对比</span>
          </template>
          <div ref="amountChart" style="width: 100%; height: 400px"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <span>单位面积用电量对比</span>
          </template>
          <div ref="consumptionChart" style="width: 100%; height: 400px"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="小区详细指标"
      width="800px"
    >
      <div v-if="selectedCommunity">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="小区名称">{{ selectedCommunity.community_name }}</el-descriptions-item>
          <el-descriptions-item label="建筑类型">{{ selectedCommunity.building_type }}</el-descriptions-item>
          <el-descriptions-item label="管理面积">{{ formatNumber(selectedCommunity.area) }} ㎡</el-descriptions-item>
          <el-descriptions-item label="电表数量">{{ selectedCommunity.meter_count }} 个</el-descriptions-item>
          <el-descriptions-item label="总用电量">{{ formatNumber(selectedCommunity.total_consumption) }} kWh</el-descriptions-item>
          <el-descriptions-item label="总电费">{{ formatNumber(selectedCommunity.total_amount) }} 元</el-descriptions-item>
          <el-descriptions-item label="单位面积用电">{{ formatNumber(selectedCommunity.consumption_per_sqm) }} kWh/㎡</el-descriptions-item>
          <el-descriptions-item label="单位面积电费">{{ formatNumber(selectedCommunity.amount_per_sqm) }} 元/㎡</el-descriptions-item>
          <el-descriptions-item label="平均电表电费">{{ formatNumber(selectedCommunity.amount_per_meter) }} 元</el-descriptions-item>
          <el-descriptions-item label="平均单价">{{ formatNumber(selectedCommunity.avg_unit_price) }} 元/kWh</el-descriptions-item>
        </el-descriptions>

        <el-divider>设备能效分析</el-divider>

        <el-table :data="getTypeEfficiencyData()" border style="width: 100%">
          <el-table-column prop="type" label="电表类型" />
          <el-table-column prop="count" label="数量" align="center" />
          <el-table-column prop="avg_consumption" label="平均用电量(kWh)" align="right">
            <template #default="scope">{{ formatNumber(scope.row.avg_consumption) }}</template>
          </el-table-column>
          <el-table-column prop="avg_amount" label="平均电费(元)" align="right">
            <template #default="scope">{{ formatNumber(scope.row.avg_amount) }}</template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, RefreshRight, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import analysisApi from '../api/analysis'
import communityApi from '../api/community'

// 数据
const loading = ref(false)
const communities = ref([])
const communityMetrics = ref([])
const overallStats = ref(null)
const detailDialogVisible = ref(false)
const selectedCommunity = ref(null)

// 筛选条件
const filterForm = ref({
  dateRange: null,
  community_ids: []
})

// 图表实例
const amountChart = ref(null)
const consumptionChart = ref(null)
let amountChartInstance = null
let consumptionChartInstance = null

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

    if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
      params.start_date = filterForm.value.dateRange[0]
      params.end_date = filterForm.value.dateRange[1]
    }

    if (filterForm.value.community_ids.length > 0) {
      params.community_ids = filterForm.value.community_ids
    }

    const result = await analysisApi.getStandardizedMetrics(params)

    if (result.success) {
      communityMetrics.value = result.community_metrics
      overallStats.value = result.overall_stats

      // 渲染图表
      nextTick(() => {
        renderCharts()
      })
    } else {
      ElMessage.error(result.message || '加载失败')
    }
  } finally {
    loading.value = false
  }
}

// 重置筛选
const resetFilter = () => {
  filterForm.value = {
    dateRange: null,
    community_ids: []
  }
  loadData()
}

// 渲染图表
const renderCharts = () => {
  if (!communityMetrics.value.length) return

  // 单位面积电费对比图
  if (!amountChartInstance) {
    amountChartInstance = echarts.init(amountChart.value)
  }

  const amountOption = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    xAxis: {
      type: 'category',
      data: communityMetrics.value.map(m => m.community_name),
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: {
      type: 'value',
      name: '元/㎡'
    },
    series: [{
      name: '单位面积电费',
      type: 'bar',
      data: communityMetrics.value.map(m => m.amount_per_sqm),
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#83bff6' },
          { offset: 1, color: '#188df0' }
        ])
      }
    }]
  }

  amountChartInstance.setOption(amountOption)

  // 单位面积用电量对比图
  if (!consumptionChartInstance) {
    consumptionChartInstance = echarts.init(consumptionChart.value)
  }

  const consumptionOption = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    xAxis: {
      type: 'category',
      data: communityMetrics.value.map(m => m.community_name),
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: {
      type: 'value',
      name: 'kWh/㎡'
    },
    series: [{
      name: '单位面积用电量',
      type: 'bar',
      data: communityMetrics.value.map(m => m.consumption_per_sqm),
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#67C23A' },
          { offset: 1, color: '#409EFF' }
        ])
      }
    }]
  }

  consumptionChartInstance.setOption(consumptionOption)
}

// 查看详情
const viewDetail = (row) => {
  selectedCommunity.value = row
  detailDialogVisible.value = true
}

// 获取设备能效数据
const getTypeEfficiencyData = () => {
  if (!selectedCommunity.value || !selectedCommunity.value.type_efficiency) {
    return []
  }

  const data = []
  for (const [type, efficiency] of Object.entries(selectedCommunity.value.type_efficiency)) {
    data.push({
      type,
      count: efficiency.count,
      avg_consumption: efficiency.avg_consumption_per_meter,
      avg_amount: efficiency.avg_amount_per_meter
    })
  }
  return data
}

// 导出数据
const exportData = async () => {
  try {
    const params = {}

    if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
      params.start_date = filterForm.value.dateRange[0]
      params.end_date = filterForm.value.dateRange[1]
    }

    if (filterForm.value.community_ids && filterForm.value.community_ids.length > 0) {
      params.community_ids = filterForm.value.community_ids
    }

    const blob = await analysisApi.exportStandardizedMetrics(params)

    // 创建下载链接
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `标准化指标对比_${new Date().toLocaleDateString().replace(/\//g, '')}.xlsx`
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

// 根据数值获取样式类名
const getValueClass = (value, type) => {
  if (!overallStats.value) return ''

  if (type === 'consumption') {
    const avg = overallStats.value.avg_consumption_per_sqm
    if (value > avg * 1.2) return 'value-high'
    if (value < avg * 0.8) return 'value-low'
  } else if (type === 'amount') {
    const avg = overallStats.value.avg_amount_per_sqm
    if (value > avg * 1.2) return 'value-high'
    if (value < avg * 0.8) return 'value-low'
  }

  return 'value-normal'
}

// 组件挂载
onMounted(() => {
  loadCommunities()
  loadData()

  // 窗口大小变化时重新渲染图表
  window.addEventListener('resize', () => {
    amountChartInstance?.resize()
    consumptionChartInstance?.resize()
  })
})
</script>

<style scoped>
.standardized-metrics {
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
  text-align: center;
}

.stat-title {
  font-size: 14px;
  color: #909399;
  margin-bottom: 10px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 5px;
}

.stat-unit {
  font-size: 14px;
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

.value-high {
  color: #F56C6C;
  font-weight: bold;
}

.value-low {
  color: #67C23A;
  font-weight: bold;
}

.value-normal {
  color: #303133;
}
</style>
