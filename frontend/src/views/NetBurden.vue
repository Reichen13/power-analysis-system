<template>
  <div class="net-burden-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>净负担分析（第三层分析）</span>
          <el-button type="primary" @click="$router.push('/income')">
            <el-icon><Money /></el-icon>
            代收代付管理
          </el-button>
        </div>
      </template>

      <!-- 筛选条件 -->
      <el-form :inline="true" style="margin-bottom: 20px">
        <el-form-item label="选择小区">
          <el-select
            v-model="selectedCommunityId"
            placeholder="请选择小区"
            @change="loadNetBurdenData"
            style="width: 220px"
          >
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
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
            @change="loadNetBurdenData"
          />
        </el-form-item>
        <el-form-item>
          <el-button @click="showAllCommunitiesComparison">查看所有小区对比</el-button>
        </el-form-item>
      </el-form>

      <!-- 核心指标卡片 -->
      <el-row :gutter="20" v-loading="loading" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card cost-card">
            <el-statistic
              title="总支出（向供电局缴纳）"
              :value="netBurdenData.summary?.total_cost || 0"
              :precision="2"
              suffix="元"
            >
              <template #prefix>
                <el-icon color="#F56C6C"><Money /></el-icon>
              </template>
            </el-statistic>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card income-card">
            <el-statistic
              title="本期应收"
              :value="netBurdenData.summary?.total_receivable || 0"
              :precision="2"
              suffix="元"
            >
              <template #prefix>
                <el-icon color="#67C23A"><Money /></el-icon>
              </template>
            </el-statistic>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card burden-card">
            <el-statistic
              title="本期实收"
              :value="netBurdenData.summary?.total_received || 0"
              :precision="2"
              suffix="元"
            >
              <template #prefix>
                <el-icon color="#E6A23C"><Wallet /></el-icon>
              </template>
            </el-statistic>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" class="stat-card rate-card">
            <el-statistic
              title="未回款"
              :value="netBurdenData.summary?.total_outstanding || 0"
              :precision="2"
              suffix="元"
            >
              <template #prefix>
                <el-icon color="#409EFF"><TrendCharts /></el-icon>
              </template>
            </el-statistic>
            <div style="margin-top: 10px; font-size: 12px; color: #909399">
              应收减实收，不能与物业净负担混淆
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="20" v-loading="loading" style="margin-bottom: 20px">
        <el-col :span="8">
          <el-card shadow="hover" class="stat-card burden-card">
            <el-statistic title="净负担（供电成本－实收）" :value="netBurdenData.summary?.net_burden || 0" :precision="2" suffix="元" />
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" class="stat-card rate-card">
            <el-statistic title="应收回款率（实收÷应收）" :value="netBurdenData.summary?.collection_rate || 0" :precision="2" suffix="%" />
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" class="stat-card rate-card">
            <el-statistic title="成本回收率（实收÷供电成本）" :value="netBurdenData.summary?.recovery_rate || 0" :precision="2" suffix="%" />
          </el-card>
        </el-col>
      </el-row>

      <!-- 瀑布图 -->
      <el-card shadow="hover" style="margin-bottom: 20px">
        <template #header>
          <span>成本流向分析（瀑布图）</span>
        </template>
        <div ref="waterfallChartRef" style="height: 350px"></div>
      </el-card>

      <!-- 收支对比图表 -->
      <el-row :gutter="20" style="margin-bottom: 20px">
        <el-col :span="12">
          <el-card shadow="hover">
            <template #header>
              <span>实收来源构成</span>
            </template>
            <div ref="incomeBreakdownChartRef" style="height: 300px"></div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="hover">
            <template #header>
              <span>支出构成（按电表类型）</span>
            </template>
            <div ref="costBreakdownChartRef" style="height: 300px"></div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 月度趋势 -->
      <el-card shadow="hover" style="margin-bottom: 20px">
        <template #header>
          <span>月度收支趋势</span>
        </template>
        <div ref="monthlyTrendChartRef" style="height: 400px"></div>
      </el-card>

      <!-- 收入明细表 -->
      <el-card shadow="hover">
        <template #header>
          <span>代收代付回款明细</span>
        </template>
        <el-table :data="netBurdenData.income_breakdown" stripe>
          <el-table-column prop="type" label="类型" min-width="150" />
          <el-table-column prop="receivable_amount" label="应收（元）" align="right" width="130">
            <template #default="{ row }">{{ row.receivable_amount.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="received_amount" label="实收（元）" align="right" width="130">
            <template #default="{ row }">
              <el-tag type="success">{{ row.received_amount.toFixed(2) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="outstanding_amount" label="未回款（元）" align="right" width="130">
            <template #default="{ row }"><span class="outstanding">{{ row.outstanding_amount.toFixed(2) }}</span></template>
          </el-table-column>
          <el-table-column prop="count" label="记录数" align="center" width="100" />
          <el-table-column label="占比" align="center" width="120">
            <template #default="{ row }">
              {{ row.receivable_amount > 0 ? ((row.received_amount / row.receivable_amount) * 100).toFixed(1) : '0.0' }}%
            </template>
          </el-table-column>
          <el-table-column label="进度条">
            <template #default="{ row }">
              <el-progress
                :percentage="Math.min(row.receivable_amount > 0 ? ((row.received_amount / row.receivable_amount) * 100) : 0, 100)"
                :stroke-width="12"
                :color="'#67C23A'"
              />
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </el-card>

    <!-- 所有小区对比对话框 -->
    <el-dialog v-model="compareDialogVisible" title="所有小区净负担对比" width="90%" top="5vh">
      <el-table :data="allCommunitiesData" stripe v-loading="compareLoading" max-height="600">
        <el-table-column type="index" label="排名" width="60" align="center" />
        <el-table-column prop="community_name" label="小区名称" width="150" fixed />
        <el-table-column prop="total_cost" label="总支出（元）" align="right" width="130">
          <template #default="{ row }">
            {{ row.total_cost.toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="total_receivable" label="应收（元）" align="right" width="120">
          <template #default="{ row }">{{ row.total_receivable.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="total_received" label="实收（元）" align="right" width="120">
          <template #default="{ row }">
            {{ row.total_received.toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="total_outstanding" label="未回款（元）" align="right" width="120">
          <template #default="{ row }">{{ row.total_outstanding.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="net_burden" label="净负担（元）" align="right" width="130" sortable>
          <template #default="{ row }">
            <el-tag :type="row.net_burden > 50000 ? 'danger' : 'warning'">
              {{ row.net_burden.toFixed(2) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="recovery_rate" label="回收率（%）" align="center" width="120" sortable>
          <template #default="{ row }">
            <el-tag :type="row.recovery_rate >= 80 ? 'success' : (row.recovery_rate >= 60 ? 'warning' : 'danger')">
              {{ row.recovery_rate.toFixed(1) }}%
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="collection_rate" label="应收回款率（%）" align="center" width="140" sortable>
          <template #default="{ row }">{{ row.collection_rate.toFixed(1) }}%</template>
        </el-table-column>
        <el-table-column prop="area" label="建筑面积（㎡）" align="right" width="130" />
        <el-table-column prop="net_burden_per_sqm" label="单位面积净负担（元/㎡）" align="right" width="180" sortable>
          <template #default="{ row }">
            {{ row.net_burden_per_sqm.toFixed(4) }}
          </template>
        </el-table-column>
        <el-table-column label="对比基准">
          <template #default="{ row }">
            <el-progress
              :percentage="(row.net_burden / maxNetBurden * 100)"
              :stroke-width="12"
              :color="getProgressColor(row.net_burden / maxNetBurden)"
            />
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, incomeApi } from '@/api'
import { Money, Wallet, TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const loading = ref(false)
const compareLoading = ref(false)
const selectedCommunityId = ref(null)
const dateRange = ref(null)
const communities = ref([])
const netBurdenData = ref({
  summary: {},
  income_breakdown: [],
  cost_breakdown: [],
  monthly_trend: []
})
const compareDialogVisible = ref(false)
const allCommunitiesData = ref([])

// 图表实例
const waterfallChartRef = ref(null)
const incomeBreakdownChartRef = ref(null)
const costBreakdownChartRef = ref(null)
const monthlyTrendChartRef = ref(null)
let waterfallChart = null
let incomeBreakdownChart = null
let costBreakdownChart = null
let monthlyTrendChart = null

const maxNetBurden = computed(() => {
  return Math.max(...allCommunitiesData.value.map(c => c.net_burden), 1)
})

const loadCommunities = async () => {
  try {
    const result = await communityApi.list()
    if (result.success) {
      communities.value = result.data
      if (communities.value.length > 0) {
        selectedCommunityId.value = communities.value[0].id
        loadNetBurdenData()
      }
    }
  } catch (error) {
    ElMessage.error('加载小区列表失败')
  }
}

const loadNetBurdenData = async () => {
  if (!selectedCommunityId.value) {
    ElMessage.warning('请先选择小区')
    return
  }

  loading.value = true
  try {
    const params = {
      community_id: selectedCommunityId.value
    }

    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }

    const result = await incomeApi.getNetBurden(params)
    if (result.success) {
      netBurdenData.value = result.data
      // 渲染图表
      renderWaterfallChart()
      renderIncomeBreakdownChart()
      renderCostBreakdownChart()
      renderMonthlyTrendChart()
    }
  } catch (error) {
    ElMessage.error('加载净负担数据失败')
  } finally {
    loading.value = false
  }
}

const showAllCommunitiesComparison = async () => {
  compareDialogVisible.value = true
  compareLoading.value = true

  try {
    const params = {}
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }

    const result = await incomeApi.getAllCommunitiesNetBurden(params)
    if (result.success) {
      allCommunitiesData.value = result.data.communities
    }
  } catch (error) {
    ElMessage.error('加载对比数据失败')
  } finally {
    compareLoading.value = false
  }
}

const renderWaterfallChart = () => {
  if (!waterfallChartRef.value) return

  if (!waterfallChart) {
    waterfallChart = echarts.init(waterfallChartRef.value)
  }

  const summary = netBurdenData.value.summary

  const option = {
    title: {
      text: '从总支出到净负担',
      left: 'center'
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow'
      },
      formatter: (params) => {
        const data = params[0]
        return `${data.name}<br/>金额: ${data.value.toFixed(2)} 元`
      }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['供电成本', '减：实收', '净负担']
    },
    yAxis: {
      type: 'value',
      name: '金额（元）',
      axisLabel: {
        formatter: '{value}'
      }
    },
    series: [
      {
        name: '金额',
        type: 'bar',
        data: [
          {
            value: summary.total_cost || 0,
            itemStyle: { color: '#F56C6C' }
          },
          {
            value: -(summary.total_received || 0),
            itemStyle: { color: '#67C23A' }
          },
          {
            value: summary.net_burden || 0,
            itemStyle: { color: '#E6A23C' }
          }
        ],
        label: {
          show: true,
          position: 'top',
          formatter: (params) => {
            return Math.abs(params.value).toFixed(2) + ' 元'
          }
        }
      }
    ]
  }

  waterfallChart.setOption(option)
}

const renderIncomeBreakdownChart = () => {
  if (!incomeBreakdownChartRef.value) return

  if (!incomeBreakdownChart) {
    incomeBreakdownChart = echarts.init(incomeBreakdownChartRef.value)
  }

  const data = netBurdenData.value.income_breakdown.map(item => ({
    name: item.type,
    value: item.received_amount
  }))

  const option = {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} 元 ({d}%)'
    },
    legend: {
      orient: 'vertical',
      right: 10,
      top: 'center'
    },
    series: [
      {
        name: '实收来源',
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 10,
          borderColor: '#fff',
          borderWidth: 2
        },
        label: {
          show: false
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: 'bold'
          }
        },
        labelLine: {
          show: false
        },
        data: data
      }
    ]
  }

  incomeBreakdownChart.setOption(option)
}

const renderCostBreakdownChart = () => {
  if (!costBreakdownChartRef.value) return

  if (!costBreakdownChart) {
    costBreakdownChart = echarts.init(costBreakdownChartRef.value)
  }

  const data = netBurdenData.value.cost_breakdown?.map(item => ({
    name: item.type,
    value: item.amount
  })) || []

  const option = {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} 元 ({d}%)'
    },
    legend: {
      orient: 'vertical',
      right: 10,
      top: 'center'
    },
    series: [
      {
        name: '支出类型',
        type: 'pie',
        radius: ['40%', '70%'],
        data: data
      }
    ]
  }

  costBreakdownChart.setOption(option)
}

const renderMonthlyTrendChart = () => {
  if (!monthlyTrendChartRef.value) return

  if (!monthlyTrendChart) {
    monthlyTrendChart = echarts.init(monthlyTrendChartRef.value)
  }

  const months = netBurdenData.value.monthly_trend?.map(item => item.month) || []
  const costs = netBurdenData.value.monthly_trend?.map(item => item.cost) || []
  const incomes = netBurdenData.value.monthly_trend?.map(item => item.income) || []
  const netBurdens = netBurdenData.value.monthly_trend?.map(item => item.net_burden) || []

  const option = {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: ['支出', '收入', '净负担'],
      top: 0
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
    yAxis: {
      type: 'value',
      name: '金额（元）'
    },
    series: [
      {
        name: '支出',
        type: 'line',
        data: costs,
        itemStyle: { color: '#F56C6C' },
        areaStyle: { opacity: 0.3 }
      },
      {
        name: '收入',
        type: 'line',
        data: incomes,
        itemStyle: { color: '#67C23A' },
        areaStyle: { opacity: 0.3 }
      },
      {
        name: '净负担',
        type: 'line',
        data: netBurdens,
        itemStyle: { color: '#E6A23C' },
        lineStyle: { width: 3 }
      }
    ]
  }

  monthlyTrendChart.setOption(option)
}

const getProgressColor = (ratio) => {
  if (ratio > 0.8) return '#F56C6C'
  if (ratio > 0.6) return '#E6A23C'
  if (ratio > 0.4) return '#409EFF'
  return '#67C23A'
}

onMounted(() => {
  loadCommunities()

  // 窗口大小改变时重新渲染图表
  window.addEventListener('resize', () => {
    waterfallChart?.resize()
    incomeBreakdownChart?.resize()
    costBreakdownChart?.resize()
    monthlyTrendChart?.resize()
  })
})
</script>

<style scoped>
.net-burden-page {
  padding: 20px;
}

.stat-card {
  text-align: center;
  transition: transform 0.3s;
}

.stat-card:hover {
  transform: translateY(-5px);
}

.cost-card {
  border-left: 4px solid #F56C6C;
}

.income-card {
  border-left: 4px solid #67C23A;
}

.burden-card {
  border-left: 4px solid #E6A23C;
}

.rate-card {
  border-left: 4px solid #409EFF;
}
</style>
