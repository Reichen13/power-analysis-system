<template>
  <div class="cost-reduction-page">
    <el-card class="header-card" shadow="hover">
      <div class="header-content">
        <div class="header-text">
          <h2>降本增效建议 Dashboard</h2>
          <p>基于多维度标签分析，为您提供精准的节能减排路径</p>
        </div>
        <el-select v-model="selectedCommunity" placeholder="选择小区进行专项分析" clearable @change="loadRecommendations" style="width: 250px">
          <el-option v-for="c in communities" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </div>
    </el-card>

    <div v-loading="loading">
      <!-- 汇总板块 -->
      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="8">
          <el-card shadow="hover" class="impact-card high">
            <div class="impact-title">
              <el-icon><TrendCharts /></el-icon> 高影响力建议
            </div>
            <div class="impact-value">{{ stats.highImpact }}</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" class="impact-card medium">
            <div class="impact-title">
              <el-icon><Histogram /></el-icon> 中影响力建议
            </div>
            <div class="impact-value">{{ stats.mediumImpact }}</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" class="impact-card savings">
            <div class="impact-title">
              <el-icon><Money /></el-icon> 预估优化空间
            </div>
            <div class="impact-value">15% - 25%</div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 建议列表 -->
      <div class="recommendations-container" style="margin-top: 20px">
        <el-row :gutter="20">
          <el-col :span="12" v-for="(rec, index) in recommendations" :key="index" style="margin-bottom: 20px">
            <el-card shadow="hover" class="rec-card">
              <template #header>
                <div class="rec-header">
                  <el-tag :type="getTagType(rec.impact)" effect="dark">{{ rec.impact === 'high' ? '高影响' : '中影响' }}</el-tag>
                  <span class="rec-title">{{ rec.title }}</span>
                </div>
              </template>
              <div class="rec-body">
                <div class="rec-desc">
                  <strong>发现：</strong>{{ rec.description }}
                </div>
                <div class="rec-suggest">
                  <strong>建议：</strong>{{ rec.suggestion }}
                </div>
                <div class="rec-saving">
                  <strong>优化空间：</strong><span class="saving-highlight">{{ rec.potential_saving }}</span>
                </div>
              </div>
              <div class="rec-footer">
                <el-button type="primary" link @click="goToMeters(rec.type)">查看相关电表</el-button>
                <el-button type="success" size="small" @click="createTask(rec)">转化为整改任务</el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-empty v-if="recommendations.length === 0" description="暂无降本建议，请确保已为电表维护“精细化管理标签”" />
      </div>

      <!-- 专家贴士 -->
      <el-card shadow="hover" style="margin-top: 20px">
        <template #header>
          <div class="expert-header">
            <el-icon><Management /></el-icon>
            <span>节能管理专家建议</span>
          </div>
        </template>
        <el-row :gutter="20">
          <el-col :span="8">
            <div class="tip-item">
              <div class="tip-icon"><CircleCheck /></div>
              <div class="tip-content">
                <h5>分时段管控</h5>
                <p>公共照明建议按季节调整开启时间，夏季可推迟30-60分钟开启。</p>
              </div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="tip-item">
              <div class="tip-icon"><CircleCheck /></div>
              <div class="tip-content">
                <h5>变频驱动</h5>
                <p>电梯和生活水泵建议检查是否安装变频驱动，节能效果可达30%以上。</p>
              </div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="tip-item">
              <div class="tip-icon"><CircleCheck /></div>
              <div class="tip-content">
                <h5>回收率监控</h5>
                <p>定期核核对商铺、充电桩、移动基站的收缴率，减少费用流失。</p>
              </div>
            </div>
          </el-col>
        </el-row>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { costAnalysisApi, communityApi } from '@/api'
import { TrendCharts, Histogram, Money, CircleCheck, Management } from '@element-plus/icons-vue'

const router = useRouter()

const loading = ref(false)
const communities = ref([])
const selectedCommunity = ref(null)
const recommendations = ref([])

const stats = computed(() => {
  return {
    highImpact: recommendations.value.filter(r => r.impact === 'high').length,
    mediumImpact: recommendations.value.filter(r => r.impact === 'medium').length
  }
})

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

const loadRecommendations = async () => {
  loading.value = true
  try {
    const params = {}
    if (selectedCommunity.value) params.community_id = selectedCommunity.value
    const result = await costAnalysisApi.getRecommendations(params)
    if (result.success) {
      recommendations.value = result.data
    }
  } catch (error) {
    ElMessage.error('获取建议失败')
  } finally {
    loading.value = false
  }
}

const getTagType = (impact) => {
  return impact === 'high' ? 'danger' : 'warning'
}

const goToMeters = (type) => {
  router.push({
    path: '/meter',
    query: { filter: type }
  })
}

const createTask = (rec) => {
  // 跳转到工作台并带入建议内容
  const treatmentData = {
    anomaly_type: 'optimization',
    anomaly_description: `[节能降本建议] ${rec.title}: ${rec.description}\n建议措施: ${rec.suggestion}`,
    priority: rec.impact === 'high' ? 'high' : 'normal',
    status: 'pending'
  }
  
  router.push({
    path: '/anomaly-treatment',
    query: {
      action: 'create',
      data: JSON.stringify(treatmentData)
    }
  })
}

onMounted(() => {
  loadCommunities()
  loadRecommendations()
})
</script>

<style scoped>
.cost-reduction-page {
  padding: 20px;
}

.header-card {
  background: linear-gradient(135deg, #1f2d3d 0%, #304156 100%);
  color: white;
  border: none;
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-text h2 {
  margin: 0;
  font-size: 24px;
}

.header-text p {
  margin: 10px 0 0 0;
  opacity: 0.8;
}

.impact-card {
  text-align: center;
  padding: 10px;
  border-radius: 12px;
}

.impact-card.high {
  background: #fef0f0;
  border-bottom: 4px solid #f56c6c;
}

.impact-card.medium {
  background: #fdf6ec;
  border-bottom: 4px solid #e6a23c;
}

.impact-card.savings {
  background: #f0f9eb;
  border-bottom: 4px solid #67c23a;
}

.impact-title {
  font-size: 14px;
  color: #606266;
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
}

.impact-value {
  font-size: 32px;
  font-weight: bold;
}

.high .impact-value { color: #f56c6c; }
.medium .impact-value { color: #e6a23c; }
.savings .impact-value { color: #67c23a; }

.rec-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.rec-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.rec-title {
  font-weight: bold;
  font-size: 16px;
}

.rec-body {
  flex: 1;
}

.rec-desc, .rec-suggest, .rec-saving {
  margin-bottom: 15px;
  line-height: 1.6;
  font-size: 14px;
}

.saving-highlight {
  color: #67c23a;
  font-weight: bold;
  font-size: 16px;
}

.rec-footer {
  margin-top: 10px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 1px hide;
}

.expert-header {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: bold;
  font-size: 18px;
  color: #409eff;
}

.tip-item {
  display: flex;
  gap: 15px;
}

.tip-icon {
  font-size: 24px;
  color: #67c23a;
}

.tip-content h5 {
  margin: 0 0 8px 0;
  font-size: 16px;
}

.tip-content p {
  margin: 0;
  font-size: 13px;
  color: #909399;
  line-height: 1.5;
}
</style>
