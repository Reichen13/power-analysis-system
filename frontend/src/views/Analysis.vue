<template>
  <div class="analysis-page">
    <!-- 选择分析对象 -->
    <el-card style="margin-bottom: 20px">
      <el-row :gutter="20">
        <el-col :span="8">
          <el-select
            v-model="analysisType"
            placeholder="选择分析类型"
            style="width: 100%"
            @change="handleTypeChange"
          >
            <el-option label="第一层 - 电表分析" value="meter" />
            <el-option label="第二层 - 小区分析" value="community" />
          </el-select>
        </el-col>
        <el-col :span="8">
          <el-select
            v-if="analysisType === 'meter'"
            v-model="selectedMeter"
            placeholder="选择电表"
            style="width: 100%"
            filterable
            @change="loadMeterAnalysis"
          >
            <el-option
              v-for="meter in meters"
              :key="meter.id"
              :label="`${meter.meter_no} - ${meter.community_name}`"
              :value="meter.id"
            />
          </el-select>
          <el-select
            v-else-if="analysisType === 'community'"
            v-model="selectedCommunity"
            placeholder="选择小区"
            style="width: 100%"
            @change="loadCommunityAnalysis"
          >
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
          </el-select>
        </el-col>
        <el-col :span="8">
          <el-button type="primary" @click="loadAnalysis" :loading="loading">
            <el-icon><Search /></el-icon>
            分析
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 电表分析结果 -->
    <div v-if="analysisType === 'meter' && meterAnalysisData">
      <!-- 统计卡片 -->
      <el-row :gutter="20" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-card>
            <el-statistic title="总用电量(kWh)" :value="meterAnalysisData.stats.total_consumption" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="总电费(元)" :value="meterAnalysisData.stats.total_amount" :precision="2" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="平均用电量(kWh)" :value="meterAnalysisData.stats.avg_consumption" :precision="2" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="异常次数" :value="meterAnalysisData.anomalies.length">
              <template #suffix>
                <el-tag v-if="meterAnalysisData.anomalies.length > 0" type="warning" size="small">
                  需关注
                </el-tag>
              </template>
            </el-statistic>
          </el-card>
        </el-col>
      </el-row>

      <!-- 同比环比 -->
      <el-card v-if="meterAnalysisData.comparison" style="margin-bottom: 20px">
        <template #header>
          <span>同比环比分析</span>
        </template>
        <el-row :gutter="20">
          <el-col :span="12" v-if="meterAnalysisData.comparison.mom">
            <el-descriptions title="环比（上月）" :column="1" border>
              <el-descriptions-item label="本期用电量">
                {{ meterAnalysisData.comparison.mom.current }} kWh
              </el-descriptions-item>
              <el-descriptions-item label="上期用电量">
                {{ meterAnalysisData.comparison.mom.previous }} kWh
              </el-descriptions-item>
              <el-descriptions-item label="变化率">
                <el-tag :type="getChangeRateType(meterAnalysisData.comparison.mom.change_rate)">
                  {{ meterAnalysisData.comparison.mom.change_rate }}%
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </el-col>
          <el-col :span="12" v-if="meterAnalysisData.comparison.yoy">
            <el-descriptions title="同比（去年同月）" :column="1" border>
              <el-descriptions-item label="本期用电量">
                {{ meterAnalysisData.comparison.yoy.current }} kWh
              </el-descriptions-item>
              <el-descriptions-item label="去年同期">
                {{ meterAnalysisData.comparison.yoy.previous }} kWh
              </el-descriptions-item>
              <el-descriptions-item label="变化率">
                <el-tag :type="getChangeRateType(meterAnalysisData.comparison.yoy.change_rate)">
                  {{ meterAnalysisData.comparison.yoy.change_rate }}%
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </el-col>
        </el-row>
      </el-card>

      <!-- 趋势图 -->
      <el-card style="margin-bottom: 20px">
        <template #header>
          <span>用电趋势</span>
        </template>
        <div ref="meterChartRef" style="width: 100%; height: 400px"></div>
      </el-card>

      <!-- 异常检测 -->
      <el-card v-if="meterAnalysisData.anomalies.length > 0">
        <template #header>
          <span>异常检测结果</span>
        </template>
        <el-table :data="meterAnalysisData.anomalies" border>
          <el-table-column prop="date" label="日期" />
          <el-table-column prop="consumption" label="用电量(kWh)" />
          <el-table-column prop="z_score" label="Z-Score" />
          <el-table-column prop="level" label="异常等级">
            <template #default="{ row }">
              <el-tag :type="row.level === 'severe' ? 'danger' : 'warning'">
                {{ row.level === 'severe' ? '严重' : '中度' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <!-- 小区分析结果 -->
    <div v-if="analysisType === 'community' && communityAnalysisData">
      <!-- 汇总统计 -->
      <el-row :gutter="20" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-card>
            <el-statistic title="电表数量" :value="communityAnalysisData.summary.total_meters" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="总用电量(kWh)" :value="communityAnalysisData.summary.total_consumption" :precision="2" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="总电费(元)" :value="communityAnalysisData.summary.total_amount" :precision="2" />
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card>
            <el-statistic title="月均电费(元)" :value="communityAnalysisData.summary.avg_monthly_amount" :precision="2" />
          </el-card>
        </el-col>
      </el-row>

      <!-- 分类统计 -->
      <el-card style="margin-bottom: 20px">
        <template #header>
          <span>按电表类型统计</span>
        </template>
        <el-row :gutter="20">
          <el-col :span="12">
            <div ref="typeChartRef" style="width: 100%; height: 300px"></div>
          </el-col>
          <el-col :span="12">
            <el-table :data="typeStatsTableData" border>
              <el-table-column prop="type" label="电表类型" />
              <el-table-column prop="count" label="数量" />
              <el-table-column prop="consumption" label="用电量(kWh)" />
              <el-table-column prop="amount" label="电费(元)" />
            </el-table>
          </el-col>
        </el-row>
      </el-card>

      <!-- 趋势图 -->
      <el-card>
        <template #header>
          <span>小区用电趋势</span>
        </template>
        <div ref="communityChartRef" style="width: 100%; height: 400px"></div>
      </el-card>
    </div>

    <!-- 无数据提示 -->
    <el-empty v-if="!loading && !meterAnalysisData && !communityAnalysisData" description="请选择分析对象" />
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi, analysisApi } from '@/api'
import { Search } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const loading = ref(false)
const analysisType = ref('meter')
const selectedMeter = ref(null)
const selectedCommunity = ref(null)
const meters = ref([])
const communities = ref([])
const meterAnalysisData = ref(null)
const communityAnalysisData = ref(null)
const typeStatsTableData = ref([])

const meterChartRef = ref(null)
const communityChartRef = ref(null)
const typeChartRef = ref(null)

let meterChart = null
let communityChart = null
let typeChart = null

const loadMasters = async () => {
  try {
    const [meterResult, commResult] = await Promise.all([
      meterApi.list(),
      communityApi.list()
    ])

    if (meterResult.success) {
      meters.value = meterResult.data
    }

    if (commResult.success) {
      communities.value = commResult.data
    }
  } catch (error) {
    console.error('加载基础数据失败:', error)
  }
}

const handleTypeChange = () => {
  selectedMeter.value = null
  selectedCommunity.value = null
  meterAnalysisData.value = null
  communityAnalysisData.value = null
}

const loadAnalysis = () => {
  if (analysisType.value === 'meter') {
    loadMeterAnalysis()
  } else if (analysisType.value === 'community') {
    loadCommunityAnalysis()
  }
}

const loadMeterAnalysis = async () => {
  if (!selectedMeter.value) {
    ElMessage.warning('请选择电表')
    return
  }

  loading.value = true
  try {
    const result = await analysisApi.analyzeMeter(selectedMeter.value)

    if (result.success) {
      meterAnalysisData.value = result
      await nextTick()
      renderMeterChart()
    } else {
      ElMessage.error(result.message || '分析失败')
    }
  } catch (error) {
    ElMessage.error('分析失败')
  } finally {
    loading.value = false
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

      // 转换类型统计数据为表格格式
      typeStatsTableData.value = Object.entries(result.type_stats).map(([type, stats]) => ({
        type,
        count: stats.count,
        consumption: stats.consumption.toFixed(2),
        amount: stats.amount.toFixed(2)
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

const renderMeterChart = () => {
  if (!meterChartRef.value || !meterAnalysisData.value) return

  if (meterChart) {
    meterChart.dispose()
  }

  meterChart = echarts.init(meterChartRef.value)

  const dates = meterAnalysisData.value.trend_data.map(item => item.date)
  const consumptions = meterAnalysisData.value.trend_data.map(item => item.consumption)
  const amounts = meterAnalysisData.value.trend_data.map(item => item.amount)

  const option = {
    tooltip: {
      trigger: 'axis'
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
      data: dates
    },
    yAxis: [
      {
        type: 'value',
        name: '用电量(kWh)',
        position: 'left'
      },
      {
        type: 'value',
        name: '电费(元)',
        position: 'right'
      }
    ],
    series: [
      {
        name: '用电量',
        type: 'line',
        data: consumptions,
        smooth: true,
        itemStyle: { color: '#409EFF' }
      },
      {
        name: '电费',
        type: 'line',
        yAxisIndex: 1,
        data: amounts,
        smooth: true,
        itemStyle: { color: '#67C23A' }
      }
    ]
  }

  meterChart.setOption(option)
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
      trigger: 'axis'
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
      data: dates
    },
    yAxis: [
      {
        type: 'value',
        name: '用电量(kWh)',
        position: 'left'
      },
      {
        type: 'value',
        name: '电费(元)',
        position: 'right'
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
      left: 'left'
    },
    series: [
      {
        name: '电费占比',
        type: 'pie',
        radius: '50%',
        data: data,
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowOffsetX: 0,
            shadowColor: 'rgba(0, 0, 0, 0.5)'
          }
        }
      }
    ]
  }

  typeChart.setOption(option)
}

const getChangeRateType = (rate) => {
  const absRate = Math.abs(rate)
  if (absRate > 20) return 'danger'
  if (absRate > 10) return 'warning'
  return 'success'
}

onMounted(() => {
  loadMasters()

  // 响应式图表
  window.addEventListener('resize', () => {
    meterChart?.resize()
    communityChart?.resize()
    typeChart?.resize()
  })
})
</script>

<style scoped>
.analysis-page {
  padding: 20px;
}
</style>
