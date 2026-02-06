<template>
  <div class="home">
    <el-row :gutter="20">
      <el-col :span="6" v-for="card in statsCards" :key="card.title">
        <el-card shadow="hover" class="stats-card">
          <div class="stats-content">
            <div class="stats-icon" :style="{ backgroundColor: card.color }">
              <el-icon :size="32"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stats-info">
              <div class="stats-value">{{ card.value }}</div>
              <div class="stats-label">{{ card.title }}</div>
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
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>使用指南</span>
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
            title="数据准备建议"
            type="success"
            description="建议至少导入3个月以上的历史数据，以获得更准确的分析结果"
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
import { OfficeBuilding, Odometer, Document, TrendCharts } from '@element-plus/icons-vue'

const router = useRouter()
const statsCards = ref([
  { title: '小区数量', value: 0, icon: OfficeBuilding, color: '#409EFF' },
  { title: '电表数量', value: 0, icon: Odometer, color: '#67C23A' },
  { title: '数据记录', value: 0, icon: Document, color: '#E6A23C' },
  { title: '异常检测', value: 0, icon: TrendCharts, color: '#F56C6C' }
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

const goToNextStep = () => {
  const routes = ['/community', '/meter', '/import', '/analysis']
  router.push(routes[activeStep.value])
}

onMounted(() => {
  loadStats()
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

.card-header {
  font-weight: bold;
  font-size: 16px;
}
</style>
