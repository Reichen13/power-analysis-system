<template>
  <div class="health-score-page">
    <el-card shadow="hover" class="header-card">
      <h2>电表健康度评分</h2>
      <p class="description">通过多维度评估电表运行状态，及时发现潜在问题</p>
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
        <el-card shadow="hover" class="stat-card healthy-card">
          <div class="stat-icon">
            <el-icon><CircleCheck /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">健康</div>
            <div class="stat-value">{{ statistics.healthy_count }}</div>
            <div class="stat-desc">80-100分</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card attention-card">
          <div class="stat-icon">
            <el-icon><View /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">关注</div>
            <div class="stat-value">{{ statistics.attention_count }}</div>
            <div class="stat-desc">60-79分</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card warning-card">
          <div class="stat-icon">
            <el-icon><Warning /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">预警</div>
            <div class="stat-value">{{ statistics.warning_count }}</div>
            <div class="stat-desc">40-59分</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card abnormal-card">
          <div class="stat-icon">
            <el-icon><CircleClose /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-title">异常</div>
            <div class="stat-value">{{ statistics.abnormal_count }}</div>
            <div class="stat-desc">0-39分</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 健康度列表 -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="card-header">
          <span>健康度评分列表（平均分：{{ statistics?.avg_score || '-' }}）</span>
          <el-button type="primary" size="small" @click="exportData">
            <el-icon><Download /></el-icon>
            导出报表
          </el-button>
        </div>
      </template>

      <el-table
        :data="healthScores"
        stripe
        border
        v-loading="loading"
        style="width: 100%"
        :default-sort="{ prop: 'total_score', order: 'descending' }"
      >
        <el-table-column type="index" label="排名" width="80" align="center" />
        <el-table-column prop="meter_no" label="电表编号" width="120" fixed />
        <el-table-column prop="meter_type" label="电表类型" width="120" />
        <el-table-column prop="total_score" label="综合得分" width="120" align="center" sortable>
          <template #default="scope">
            <div class="score-cell">
              <el-progress
                :percentage="scope.row.total_score"
                :color="scope.row.health_color"
                :stroke-width="20"
              />
              <span class="score-value" :style="{ color: scope.row.health_color }">
                {{ scope.row.total_score }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="health_label" label="健康等级" width="100" align="center">
          <template #default="scope">
            <el-tag :color="scope.row.health_color" style="color: white; border: none">
              {{ scope.row.health_label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="评分详情" width="400">
          <template #default="scope">
            <div class="score-breakdown">
              <div class="score-item">
                <span class="score-label">稳定性:</span>
                <el-progress
                  :percentage="(scope.row.score_breakdown.stability.score / 40) * 100"
                  :stroke-width="12"
                  :show-text="false"
                  color="#409EFF"
                />
                <span class="score-text">{{ scope.row.score_breakdown.stability.score }}/40</span>
              </div>
              <div class="score-item">
                <span class="score-label">合理性:</span>
                <el-progress
                  :percentage="(scope.row.score_breakdown.rationality.score / 30) * 100"
                  :stroke-width="12"
                  :show-text="false"
                  color="#67C23A"
                />
                <span class="score-text">{{ scope.row.score_breakdown.rationality.score }}/30</span>
              </div>
              <div class="score-item">
                <span class="score-label">经济性:</span>
                <el-progress
                  :percentage="(scope.row.score_breakdown.economy.score / 20) * 100"
                  :stroke-width="12"
                  :show-text="false"
                  color="#E6A23C"
                />
                <span class="score-text">{{ scope.row.score_breakdown.economy.score }}/20</span>
              </div>
              <div class="score-item">
                <span class="score-label">趋势性:</span>
                <el-progress
                  :percentage="(scope.row.score_breakdown.trend.score / 10) * 100"
                  :stroke-width="12"
                  :show-text="false"
                  color="#909399"
                />
                <span class="score-text">{{ scope.row.score_breakdown.trend.score }}/10</span>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="scope">
            <el-button type="primary" link size="small" @click="viewDetail(scope.row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="健康度评分详情"
      width="700px"
    >
      <div v-if="selectedScore">
        <el-row :gutter="20">
          <el-col :span="12">
            <div class="detail-score">
              <div class="score-circle" :style="{ borderColor: selectedScore.health_color }">
                <div class="score-number" :style="{ color: selectedScore.health_color }">
                  {{ selectedScore.total_score }}
                </div>
                <div class="score-label">{{ selectedScore.health_label }}</div>
              </div>
            </div>
          </el-col>
          <el-col :span="12">
            <el-descriptions :column="1" border>
              <el-descriptions-item label="电表编号">{{ selectedScore.meter_no }}</el-descriptions-item>
              <el-descriptions-item label="电表类型">{{ selectedScore.meter_type }}</el-descriptions-item>
              <el-descriptions-item label="健康等级">
                <el-tag :color="selectedScore.health_color" style="color: white; border: none">
                  {{ selectedScore.health_label }}
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </el-col>
        </el-row>

        <el-divider>评分详情</el-divider>

        <el-descriptions :column="1" border>
          <el-descriptions-item label="稳定性评分">
            <div class="detail-item">
              <span>{{ selectedScore.score_breakdown.stability.score }}/{{ selectedScore.score_breakdown.stability.max_score }}</span>
              <div class="detail-desc">
                {{ selectedScore.score_breakdown.stability.description }}
                （变异系数: {{ selectedScore.score_breakdown.stability.cv }}）
              </div>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="合理性评分">
            <div class="detail-item">
              <span>{{ selectedScore.score_breakdown.rationality.score }}/{{ selectedScore.score_breakdown.rationality.max_score }}</span>
              <div class="detail-desc">{{ selectedScore.score_breakdown.rationality.description }}</div>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="经济性评分">
            <div class="detail-item">
              <span>{{ selectedScore.score_breakdown.economy.score }}/{{ selectedScore.score_breakdown.economy.max_score }}</span>
              <div class="detail-desc">
                {{ selectedScore.score_breakdown.economy.description }}
                （单位成本: {{ selectedScore.score_breakdown.economy.unit_cost }} 元/kWh）
              </div>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="趋势性评分">
            <div class="detail-item">
              <span>{{ selectedScore.score_breakdown.trend.score }}/{{ selectedScore.score_breakdown.trend.max_score }}</span>
              <div class="detail-desc">{{ selectedScore.score_breakdown.trend.description }}</div>
            </div>
          </el-descriptions-item>
        </el-descriptions>

        <el-divider>统计信息</el-divider>

        <el-descriptions :column="2" border>
          <el-descriptions-item label="平均用电量">{{ selectedScore.statistics.mean_consumption }} kWh</el-descriptions-item>
          <el-descriptions-item label="用电波动">{{ selectedScore.statistics.std_consumption }} kWh</el-descriptions-item>
          <el-descriptions-item label="平均单价">{{ selectedScore.statistics.unit_cost }} 元/kWh</el-descriptions-item>
          <el-descriptions-item label="记录数量">{{ selectedScore.statistics.record_count }} 条</el-descriptions-item>
        </el-descriptions>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Search,
  RefreshRight,
  CircleCheck,
  View,
  Warning,
  CircleClose,
  Download
} from '@element-plus/icons-vue'
import analysisApi from '../api/analysis'
import communityApi from '../api/community'

// 数据
const loading = ref(false)
const communities = ref([])
const healthScores = ref([])
const statistics = ref(null)
const detailDialogVisible = ref(false)
const selectedScore = ref(null)

// 筛选条件
const filterForm = ref({
  community_id: null,
  dateRange: null
})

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

    const result = await analysisApi.getAllHealthScores(params)

    if (result.success) {
      healthScores.value = result.health_scores
      statistics.value = result.statistics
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
    dateRange: null
  }
  loadData()
}

// 查看详情
const viewDetail = (row) => {
  selectedScore.value = row
  detailDialogVisible.value = true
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

    const blob = await analysisApi.exportHealthScores(params)

    // 创建下载链接
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `电表健康度评分_${new Date().toLocaleDateString().replace(/\//g, '')}.xlsx`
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

// 组件挂载
onMounted(() => {
  loadCommunities()
  loadData()
})
</script>

<style scoped>
.health-score-page {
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
  color: white;
}

.healthy-card .stat-icon {
  background: linear-gradient(135deg, #67C23A 0%, #95d475 100%);
}

.attention-card .stat-icon {
  background: linear-gradient(135deg, #E6A23C 0%, #f0c78a 100%);
}

.warning-card .stat-icon {
  background: linear-gradient(135deg, #F56C6C 0%, #f89898 100%);
}

.abnormal-card .stat-icon {
  background: linear-gradient(135deg, #909399 0%, #b1b3b8 100%);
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
  font-size: 28px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 5px;
}

.stat-desc {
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

.score-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.score-value {
  font-size: 18px;
  font-weight: bold;
  min-width: 40px;
}

.score-breakdown {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.score-item {
  display: flex;
  align-items: center;
  gap: 10px;
}

.score-label {
  min-width: 60px;
  font-size: 12px;
  color: #606266;
}

.score-item :deep(.el-progress) {
  flex: 1;
}

.score-text {
  min-width: 50px;
  font-size: 12px;
  color: #909399;
  text-align: right;
}

.detail-score {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;
}

.score-circle {
  width: 150px;
  height: 150px;
  border-radius: 50%;
  border: 8px solid;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  background: #f5f7fa;
}

.score-number {
  font-size: 48px;
  font-weight: bold;
  line-height: 1;
  margin-bottom: 10px;
}

.score-circle .score-label {
  font-size: 14px;
  color: #606266;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.detail-desc {
  font-size: 12px;
  color: #909399;
}
</style>
