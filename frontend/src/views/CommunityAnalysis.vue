<template>
  <div class="community-analysis-page">
    <!-- 页面说明 -->
    <el-card shadow="hover" class="header-card">
      <h2>第二层分析 - 小区级别</h2>
      <p class="description">汇总小区所有电表数据，按类型分类统计，分析小区整体用电趋势</p>
    </el-card>

    <!-- 选择小区 -->
    <el-card shadow="hover" class="filter-card">
      <el-form :inline="true">
        <el-form-item label="选择小区">
          <el-select
            v-model="selectedCommunity"
            placeholder="请选择小区"
            style="width: 300px"
            filterable
            @change="loadCommunityAnalysis"
          >
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadCommunityAnalysis" :loading="loading">
            <el-icon><Search /></el-icon>
            分析
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 分析结果 -->
    <div v-if="communityAnalysisData">
      <!-- 汇总统计 -->
      <el-row :gutter="20" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card">
            <div class="stat-icon meter-icon">
              <el-icon><Odometer /></el-icon>
            </div>
            <div class="stat-content">
              <div class="stat-title">电表数量</div>
              <div class="stat-value">{{ communityAnalysisData.summary.total_meters }}</div>
              <div class="stat-desc">台</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card">
            <div class="stat-icon consumption-icon">
              <el-icon><Lightning /></el-icon>
            </div>
            <div class="stat-content">
              <div class="stat-title">总用电量</div>
              <div class="stat-value">{{ formatNumber(communityAnalysisData.summary.total_consumption) }}</div>
              <div class="stat-desc">kWh</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card">
            <div class="stat-icon amount-icon">
              <el-icon><Money /></el-icon>
            </div>
            <div class="stat-content">
              <div class="stat-title">总电费</div>
              <div class="stat-value">{{ formatNumber(communityAnalysisData.summary.total_amount) }}</div>
              <div class="stat-desc">元</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card">
            <div class="stat-icon avg-icon">
              <el-icon><TrendCharts /></el-icon>
            </div>
            <div class="stat-content">
              <div class="stat-title">月均电费</div>
              <div class="stat-value">{{ formatNumber(communityAnalysisData.summary.avg_monthly_amount) }}</div>
              <div class="stat-desc">元/月</div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 分类统计 -->
      <el-card shadow="hover" style="margin-bottom: 20px">
        <template #header>
          <div class="card-header">
            <span>按电表类型统计</span>
          </div>
        </template>
        <el-row :gutter="20">
          <el-col :span="12">
            <div ref="typeChartRef" style="width: 100%; height: 350px"></div>
          </el-col>
          <el-col :span="12">
            <el-table :data="typeStatsTableData" border stripe>
              <el-table-column prop="type" label="电表类型" width="120" />
              <el-table-column prop="count" label="数量" width="80" align="center" />
              <el-table-column prop="consumption" label="用电量(kWh)" align="right" />
              <el-table-column prop="amount" label="电费(元)" align="right" />
              <el-table-column prop="percent" label="占比" width="100" align="center">
                <template #default="{ row }">
                  <el-tag :type="getPercentType(row.percent)">{{ row.percent }}%</el-tag>
                </template>
              </el-table-column>
            </el-table>
          </el-col>
        </el-row>
      </el-card>

      <!-- 趋势图 -->
      <el-card shadow="hover">
        <template #header>
          <div class="card-header">
            <span>小区用电趋势</span>
          </div>
        </template>
        <div ref="communityChartRef" style="width: 100%; height: 400px"></div>
      </el-card>
    </div>

    <!-- 无数据提示 -->
    <el-empty v-if="!loading && !communityAnalysisData" description="请选择小区进行分析" />
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, analysisApi } from '@/api'
import { Search, Odometer, Lightning, Money, TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const loading = ref(false)
const selectedCommunity = ref(null)
const communities = ref([])
const communityAnalysisData = ref(null)
const typeStatsTableData = ref([])

const communityChartRef = ref(null)
const typeChartRef = ref(null)

let communityChart = null
let typeChart = null

const loadCommunities = async () => {
  try {
    const result = await communityApi.list()
    if (result.success) {
      communities.value = result.data
    }
  } catch (error) {
    console.error('加载小区列表失败:', error)
  }
}

const loadCommunityAnalysis = async () => {
  if (!selectedCommunity.value) {
    ElMessage.warning('请选择小区')
    return
  }

  loading.value = true
  try {
    const result = await analysisApi.analyzeCommunity(selectedCommunity.value)

    if (result.success) {
      communityAnalysisData.value = result

      // 计算总电费用于百分比
      const totalAmount = result.summary.total_amount

      // 转换类型统计数据为表格格式
      typeStatsTableData.value = Object.entries(result.type_stats).map(([type, stats]) => ({
        type,
        count: stats.count,
        consumption: formatNumber(stats.consumption),
        amount: formatNumber(stats.amount),
        percent: totalAmount > 0 ? ((stats.amount / totalAmount) * 100).toFixed(1) : 0
      }))

      await nextTick()
      renderCommunityChart()
      renderTypeChart()
    } else {
      ElMessage.error(result.message || '分析失败')
    }
  } catch (error) {
    ElMessage.error('分析失败')
  } finally {
    loading.value = false
  }
}

const renderCommunityChart = () => {
  if (!communityChartRef.value || !communityAnalysisData.value) return

  if (communityChart) {
    communityChart.dispose()
  }

  communityChart = echarts.init(communityChartRef.value)

  const dates = communityAnalysisData.value.trend_data.map(item => item.date)
  const consumptions = communityAnalysisData.value.trend_data.map(item => item.consumption)
  const amounts = communityAnalysisData.value.trend_data.map(item => item.amount)

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      }
    },
    legend: {
      data: ['用电量', '电费']
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '用电量(kWh)',
        position: 'left',
        axisLine: {
          show: true,
          lineStyle: { color: '#409EFF' }
        }
      },
      {
        type: 'value',
        name: '电费(元)',
        position: 'right',
        axisLine: {
          show: true,
          lineStyle: { color: '#F56C6C' }
        }
      }
    ],
    series: [
      {
        name: '用电量',
        type: 'bar',
        data: consumptions,
        itemStyle: { color: '#409EFF' }
      },
      {
        name: '电费',
        type: 'line',
        yAxisIndex: 1,
        data: amounts,
        smooth: true,
        itemStyle: { color: '#F56C6C' }
      }
    ]
  }

  communityChart.setOption(option)
}

const renderTypeChart = () => {
  if (!typeChartRef.value || !communityAnalysisData.value) return

  if (typeChart) {
    typeChart.dispose()
  }

  typeChart = echarts.init(typeChartRef.value)

  const data = Object.entries(communityAnalysisData.value.type_stats).map(([type, stats]) => ({
    name: type,
    value: stats.amount
  }))

  const option = {
    tooltip: {
      trigger: 'item',
      formatter: '{a} <br/>{b}: {c} 元 ({d}%)'
    },
    legend: {
      orient: 'vertical',
      left: 'left',
      top: 'center'
    },
    series: [
      {
        name: '电费占比',
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['60%', '50%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 10,
          borderColor: '#fff',
          borderWidth: 2
        },
        label: {
          show: true,
          formatter: '{b}: {d}%'
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: 'bold'
          }
        },
        data: data
      }
    ]
  }

  typeChart.setOption(option)
}

const formatNumber = (num) => {
  if (num === null || num === undefined) return '-'
  return Number(num).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

const getPercentType = (percent) => {
  if (percent >= 30) return 'danger'
  if (percent >= 20) return 'warning'
  return ''
}

onMounted(() => {
  loadCommunities()

  // 响应式图表
  window.addEventListener('resize', () => {
    communityChart?.resize()
    typeChart?.resize()
  })
})
</script>

<style scoped>
.community-analysis-page {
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
  color: white;
}

.meter-icon {
  background: linear-gradient(135deg, #409EFF 0%, #79bbff 100%);
}

.consumption-icon {
  background: linear-gradient(135deg, #E6A23C 0%, #f0c78a 100%);
}

.amount-icon {
  background: linear-gradient(135deg, #67C23A 0%, #95d475 100%);
}

.avg-icon {
  background: linear-gradient(135deg, #F56C6C 0%, #f89898 100%);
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

.stat-desc {
  font-size: 12px;
  color: #606266;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
