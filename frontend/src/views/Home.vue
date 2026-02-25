<template>
  <div class="home">
    <!-- 超期提醒横幅 -->
    <el-alert
      v-if="overdueCount > 0"
      :title="`有 ${overdueCount} 条异常处理记录已超期，请尽快处理！`"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 20px"
    >
      <template #default>
        <div style="display: flex; align-items: center; justify-content: space-between; width: 100%">
          <span>最长超期 {{ maxOverdueDays }} 天，涉及 {{ overdueMeters }} 个电表</span>
          <el-button type="danger" size="small" @click="goToOverdue">立即处理</el-button>
        </div>
      </template>
    </el-alert>

    <!-- 待处理异常提醒 -->
    <el-alert
      v-if="pendingAnomalies > 0 && overdueCount === 0"
      :title="`有 ${pendingAnomalies} 条异常待处理`"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 20px"
    >
      <template #default>
        <div style="display: flex; align-items: center; justify-content: space-between; width: 100%">
          <span>其中紧急 {{ urgentCount }} 条，高优先级 {{ highPriorityCount }} 条</span>
          <el-button type="warning" size="small" @click="goToTreatment">查看详情</el-button>
        </div>
      </template>
    </el-alert>

    <el-row :gutter="20">
      <el-col :span="6" v-for="card in statsCards" :key="card.title">
        <el-card shadow="hover" class="stats-card" :class="{ 'alert-card': card.alert }" @click="card.onClick && card.onClick()">
          <div class="stats-content">
            <div class="stats-icon" :style="{ backgroundColor: card.color }">
              <el-icon :size="32"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stats-info">
              <div class="stats-value">{{ card.value }}</div>
              <div class="stats-label">{{ card.title }}</div>
              <div v-if="card.subLabel" class="stats-sub-label" :style="{ color: card.subColor }">
                {{ card.subLabel }}
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>快速开始</span>
            </div>
          </template>
          <el-steps :active="activeStep" finish-status="success" align-center>
            <el-step title="创建小区" description="添加需要管理的小区信息" />
            <el-step title="添加电表" description="录入各小区的电表台账" />
            <el-step title="导入数据" description="上传供电公司的Excel数据" />
            <el-step title="查看分析" description="查看四层分析结果" />
          </el-steps>
          <div style="text-align: center; margin-top: 40px">
            <el-button type="primary" @click="goToNextStep">{{ nextStepText }}</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>系统功能</span>
            </div>
          </template>
          <el-timeline>
            <el-timeline-item timestamp="第一层分析" placement="top">
              <p>电表级别 - 单表历史对比、异常检测</p>
            </el-timeline-item>
            <el-timeline-item timestamp="第二层分析" placement="top">
              <p>小区级别 - 汇总统计、分类分析</p>
            </el-timeline-item>
            <el-timeline-item timestamp="第三层分析" placement="top">
              <p>净负担 - 收支对比、实际负担</p>
            </el-timeline-item>
            <el-timeline-item timestamp="第四层分析" placement="top">
              <p>标准化 - 单位面积指标、横向对比</p>
            </el-timeline-item>
          </el-timeline>
        </el-card>
      </el-col>
    </el-row>
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>降本增效核心洞察</span>
              <el-button type="primary" link @click="router.push('/cost-reduction')">查看全部建议</el-button>
            </div>
          </template>
          <el-row :gutter="20">
            <el-col :span="12">
              <div class="insight-item">
                <div class="insight-label">可回收成本占比</div>
                <div class="insight-value">{{ summary.recovery_rate }}%</div>
                <div class="insight-desc">提高回收率是降本的最快途径</div>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="insight-item">
                <div class="insight-label">待发现节能空间</div>
                <div class="insight-value">约 15%</div>
                <div class="insight-desc">主要集中在公共照明与地下室</div>
              </div>
            </el-col>
          </el-row>
          <el-divider />
          <div class="fast-actions">
            <el-button type="success" plain @click="router.push('/cost-reduction')">
              <el-icon><TrendCharts /></el-icon> 识别控制优化项
            </el-button>
            <el-button type="warning" plain @click="router.push('/anomaly-dashboard')">
              <el-icon><Warning /></el-icon> 处理异常漏损
            </el-button>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>系统指南</span>
            </div>
          </template>
          <el-alert
            title="数据导入格式"
            type="info"
            description="请使用系统提供的Excel模板，包含：电表编号、记录日期、用电量、电费金额等字段"
            :closable="false"
            style="margin-bottom: 15px"
          />
          <el-alert
            title="异常检测规则"
            type="warning"
            description="系统自动检测超过历史均值±2倍标准差的记录，标记为异常"
            :closable="false"
            style="margin-bottom: 15px"
          />
          <el-alert
            title="降本必修课"
            type="success"
            description="完成电表“精细化管理标签”维护是获得精准降本建议的前提"
            :closable="false"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { communityApi, meterApi } from '@/api'
import axios from 'axios'
import { OfficeBuilding, Odometer, Document, TrendCharts, Warning, Timer } from '@element-plus/icons-vue'

const router = useRouter()
const API_BASE_URL = 'http://127.0.0.1:5000/api'

// 超期相关数据
const overdueCount = ref(0)
const maxOverdueDays = ref(0)
const overdueMeters = ref(0)
const pendingAnomalies = ref(0)
const urgentCount = ref(0)
const highPriorityCount = ref(0)

const summary = ref({
  recovery_rate: 0
})

const loadSummary = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/cost-analysis/breakdown`)
    if (response.data.success) {
      summary.value.recovery_rate = response.data.data.summary.recovery_rate
    }
  } catch (error) {
    console.error('加载汇总数据失败:', error)
  }
}

const statsCards = ref([
  { title: '小区数量', value: 0, icon: OfficeBuilding, color: '#409EFF' },
  { title: '电表数量', value: 0, icon: Odometer, color: '#67C23A' },
  { title: '待处理异常', value: 0, icon: Warning, color: '#E6A23C', subLabel: '', subColor: '#F56C6C', onClick: () => router.push('/treatment') },
  { title: '超期未处理', value: 0, icon: Timer, color: '#F56C6C', subLabel: '', subColor: '#F56C6C', alert: false, onClick: () => router.push('/treatment?filter=overdue') }
])

const activeStep = ref(0)

const nextStepText = computed(() => {
  const steps = ['前往创建小区', '前往添加电表', '前往导入数据', '前往查看分析']
  return steps[activeStep.value] || '开始使用'
})

const loadStats = async () => {
  try {
    const commResult = await communityApi.list()
    if (commResult.success) {
      statsCards.value[0].value = commResult.data.length
      if (commResult.data.length > 0) activeStep.value = Math.max(activeStep.value, 1)
    }

    const meterResult = await meterApi.list()
    if (meterResult.success) {
      statsCards.value[1].value = meterResult.data.length
      if (meterResult.data.length > 0) activeStep.value = Math.max(activeStep.value, 2)
    }
  } catch (error) {
    console.error('加载统计数据失败:', error)
  }
}

// 加载异常处理统计
const loadTreatmentStats = async () => {
  try {
    // 获取统计数据
    const statsResponse = await axios.get(`${API_BASE_URL}/anomaly-treatments/statistics`)
    if (statsResponse.data.success) {
      const stats = statsResponse.data.statistics
      pendingAnomalies.value = (stats.pending || 0) + (stats.processing || 0)
      statsCards.value[2].value = pendingAnomalies.value

      if (pendingAnomalies.value > 0) {
        statsCards.value[2].subLabel = `紧急: ${stats.urgent || 0}`
        urgentCount.value = stats.urgent || 0
        highPriorityCount.value = stats.high || 0
      }
    }

    // 获取超期数据
    const overdueResponse = await axios.get(`${API_BASE_URL}/anomaly-treatments/overdue`)
    if (overdueResponse.data.success) {
      overdueCount.value = overdueResponse.data.count
      statsCards.value[3].value = overdueCount.value

      if (overdueCount.value > 0) {
        statsCards.value[3].alert = true
        const overdueData = overdueResponse.data.data
        // 计算最长超期天数
        maxOverdueDays.value = Math.max(...overdueData.map(t => t.overdue_days || 0))
        // 计算涉及电表数
        const meterIds = new Set(overdueData.map(t => t.meter_id))
        overdueMeters.value = meterIds.size
        statsCards.value[3].subLabel = `最长 ${maxOverdueDays.value} 天`
      }
    }
  } catch (error) {
    console.error('加载异常处理统计失败:', error)
  }
}

const goToNextStep = () => {
  const routes = ['/community', '/meter', '/import', '/analysis']
  router.push(routes[activeStep.value])
}

const goToOverdue = () => {
  router.push('/treatment?filter=overdue')
}

const goToTreatment = () => {
  router.push('/treatment')
}

onMounted(() => {
  loadStats()
  loadTreatmentStats()
  loadSummary()
})
</script>

<style scoped>
.home {
  padding: 20px;
}

.stats-card {
  margin-bottom: 20px;
}

.stats-content {
  display: flex;
  align-items: center;
}

.stats-icon {
  width: 60px;
  height: 60px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  margin-right: 20px;
}

.stats-info {
  flex: 1;
}

.stats-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
}

.stats-label {
  font-size: 14px;
  color: #909399;
  margin-top: 5px;
}

.stats-sub-label {
  font-size: 12px;
  margin-top: 3px;
}

.stats-card {
  cursor: pointer;
  transition: all 0.3s;
}

.stats-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.alert-card {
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

.card-header {
  font-weight: bold;
  font-size: 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.insight-item {
  text-align: center;
  padding: 10px;
}

.insight-label {
  font-size: 14px;
  color: #909399;
  margin-bottom: 8px;
}

.insight-value {
  font-size: 32px;
  font-weight: bold;
  color: #409EFF;
}

.insight-desc {
  font-size: 12px;
  color: #c0c4cc;
  margin-top: 5px;
}

.fast-actions {
  display: flex;
  justify-content: space-around;
  padding: 10px 0;
}
</style>
