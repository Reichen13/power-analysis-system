<template>
  <div>
    <!-- 页面说明 -->
    <el-alert
      title="数据管理：可以查看各小区数据统计，并对测试数据进行清理。清理操作不可恢复，请谨慎操作。"
      type="warning"
      :closable="false"
      show-icon
      style="margin-bottom: 20px"
    />

    <!-- 数据统计卡片列表 -->
    <div v-loading="loading">
      <div v-if="communities.length === 0 && !loading" style="text-align: center; padding: 60px 0; color: #909399">
        <el-icon :size="48"><Box /></el-icon>
        <p style="margin-top: 16px; font-size: 16px">暂无小区数据</p>
      </div>

      <el-row :gutter="16">
        <el-col
          v-for="comm in communities"
          :key="comm.id"
          :xs="24" :sm="24" :md="12" :lg="12" :xl="8"
          style="margin-bottom: 16px"
        >
          <el-card shadow="hover" class="community-card">
            <!-- 卡片头部 -->
            <template #header>
              <div style="display: flex; align-items: center; justify-content: space-between">
                <div style="display: flex; align-items: center; gap: 8px">
                  <el-icon color="#409EFF" :size="20"><OfficeBuilding /></el-icon>
                  <span style="font-size: 16px; font-weight: 600">{{ comm.name }}</span>
                  <el-tag v-if="comm.area > 0" size="small" type="info">{{ comm.area.toLocaleString() }} ㎡</el-tag>
                  <el-tag v-else size="small" type="warning">面积待补充</el-tag>
                </div>
                <span style="color: #909399; font-size: 13px">ID: {{ comm.id }}</span>
              </div>
            </template>

            <!-- 数据统计 -->
            <el-row :gutter="12" style="margin-bottom: 16px">
              <el-col :span="6">
                <div class="stat-item">
                  <div class="stat-value" style="color: #409EFF">{{ comm.meter_count }}</div>
                  <div class="stat-label">电表数</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="stat-item">
                  <div class="stat-value" style="color: #67C23A">{{ comm.record_count }}</div>
                  <div class="stat-label">用电记录</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="stat-item">
                  <div class="stat-value" style="color: #E6A23C">{{ comm.income_count }}</div>
                  <div class="stat-label">收入记录</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="stat-item">
                  <div class="stat-value" style="color: #F56C6C">{{ comm.anomaly_count }}</div>
                  <div class="stat-label">异常处理</div>
                </div>
              </el-col>
            </el-row>

            <!-- 时间范围 -->
            <div v-if="comm.date_range" style="margin-bottom: 12px; font-size: 13px; color: #606266">
              <el-icon style="margin-right: 4px"><Calendar /></el-icon>
              数据时间：{{ comm.date_range.start }} 至 {{ comm.date_range.end }}
            </div>
            <div v-else style="margin-bottom: 12px; font-size: 13px; color: #C0C4CC">
              <el-icon style="margin-right: 4px"><Calendar /></el-icon>
              暂无用电记录
            </div>

            <!-- 电表类型分布 -->
            <div v-if="Object.keys(comm.meter_types).length > 0" style="margin-bottom: 16px">
              <div style="font-size: 12px; color: #909399; margin-bottom: 6px">电表类型分布：</div>
              <div style="display: flex; flex-wrap: wrap; gap: 6px">
                <el-tag
                  v-for="(count, type) in comm.meter_types"
                  :key="type"
                  size="small"
                  :type="getMeterTypeTagType(type)"
                >
                  {{ type }}({{ count }})
                </el-tag>
              </div>
            </div>

            <!-- 操作按钮 -->
            <el-divider style="margin: 12px 0" />
            <div style="display: flex; gap: 8px; flex-wrap: wrap">
              <el-button
                size="small"
                type="warning"
                plain
                :icon="Delete"
                @click="handleClearRecords(comm)"
                :disabled="comm.record_count === 0"
              >
                仅清用电记录
              </el-button>
              <el-button
                size="small"
                type="danger"
                plain
                :icon="Delete"
                @click="handleClearAll(comm)"
                :disabled="comm.meter_count === 0 && comm.record_count === 0"
              >
                清理全部数据
              </el-button>
              <el-button
                size="small"
                type="danger"
                :icon="CircleClose"
                @click="handleDeleteCommunity(comm)"
              >
                删除小区
              </el-button>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <!-- 操作确认对话框 -->
    <el-dialog
      v-model="confirmDialogVisible"
      :title="confirmConfig.title"
      width="460px"
      :close-on-click-modal="false"
    >
      <el-alert
        :title="confirmConfig.message"
        :type="confirmConfig.type"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
      />

      <div v-if="confirmConfig.stats" style="background: #f5f7fa; border-radius: 4px; padding: 14px; font-size: 14px; line-height: 2">
        <div>将删除以下数据：</div>
        <div style="color: #606266">
          <el-icon><Odometer /></el-icon> 电表：<strong>{{ confirmConfig.stats.meter_count }}</strong> 个
        </div>
        <div style="color: #606266">
          <el-icon><DataLine /></el-icon> 用电记录：<strong>{{ confirmConfig.stats.record_count }}</strong> 条
        </div>
        <div v-if="confirmConfig.stats.income_count > 0" style="color: #606266">
          <el-icon><Money /></el-icon> 收入记录：<strong>{{ confirmConfig.stats.income_count }}</strong> 条
        </div>
        <div v-if="confirmConfig.stats.anomaly_count > 0" style="color: #606266">
          <el-icon><Warning /></el-icon> 异常处理：<strong>{{ confirmConfig.stats.anomaly_count }}</strong> 条
        </div>
      </div>

      <div style="margin-top: 16px; font-size: 13px; color: #F56C6C">
        <el-icon><WarningFilled /></el-icon> 此操作不可恢复，请确认后再继续。
      </div>

      <template #footer>
        <el-button @click="confirmDialogVisible = false">取消</el-button>
        <el-button
          :type="confirmConfig.btnType || 'danger'"
          :loading="operating"
          @click="handleConfirmOperation"
        >
          确认{{ confirmConfig.btnText || '删除' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Delete, CircleClose, OfficeBuilding, Calendar,
  Odometer, DataLine, Money, Warning, WarningFilled, Box
} from '@element-plus/icons-vue'
import request from '@/utils/request'

const loading = ref(false)
const operating = ref(false)
const communities = ref([])
const confirmDialogVisible = ref(false)
const confirmConfig = ref({})
const pendingOperation = ref(null)

const loadStats = async () => {
  loading.value = true
  try {
    const result = await request.get('/data-management/stats')
    if (result.success) {
      communities.value = result.data
    }
  } catch (e) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const getMeterTypeTagType = (type) => {
  const map = {
    '电梯': '',
    '公共照明': 'success',
    '水泵': 'info',
    '消防设备': 'warning',
    '配电设备': 'danger',
    '空调': '',
    '充电桩': 'success'
  }
  return map[type] ?? 'info'
}

// 仅清理用电记录
const handleClearRecords = (comm) => {
  confirmConfig.value = {
    title: '确认清理用电记录',
    message: `将清理小区【${comm.name}】的所有用电记录，保留小区和电表信息。`,
    type: 'warning',
    btnText: '清理',
    btnType: 'warning',
    stats: { meter_count: 0, record_count: comm.record_count, income_count: 0, anomaly_count: 0 }
  }
  pendingOperation.value = () => doRequest('DELETE', `/data-management/community/${comm.id}/records`)
  confirmDialogVisible.value = true
}

// 清理全部数据（保留小区）
const handleClearAll = (comm) => {
  confirmConfig.value = {
    title: '确认清理全部数据',
    message: `将清理小区【${comm.name}】的电表和所有记录，小区本身保留。`,
    type: 'error',
    btnText: '清理',
    stats: {
      meter_count: comm.meter_count,
      record_count: comm.record_count,
      income_count: comm.income_count,
      anomaly_count: comm.anomaly_count
    }
  }
  pendingOperation.value = () => doRequest('DELETE', `/data-management/community/${comm.id}/clear`)
  confirmDialogVisible.value = true
}

// 删除小区（含全部数据）
const handleDeleteCommunity = (comm) => {
  confirmConfig.value = {
    title: '确认删除小区',
    message: `将完全删除小区【${comm.name}】及其所有数据，此操作不可恢复！`,
    type: 'error',
    btnText: '删除',
    stats: {
      meter_count: comm.meter_count,
      record_count: comm.record_count,
      income_count: comm.income_count,
      anomaly_count: comm.anomaly_count
    }
  }
  pendingOperation.value = () => doRequest('DELETE', `/data-management/community/${comm.id}`)
  confirmDialogVisible.value = true
}

const doRequest = async (method, url) => {
  const result = await request({ method, url })
  return result
}

const handleConfirmOperation = async () => {
  if (!pendingOperation.value) return
  operating.value = true
  try {
    const result = await pendingOperation.value()
    if (result.success) {
      ElMessage.success(result.message)
      confirmDialogVisible.value = false
      await loadStats()
    } else {
      ElMessage.error(result.message || '操作失败')
    }
  } catch (e) {
    ElMessage.error('操作失败，请稍后重试')
  } finally {
    operating.value = false
    pendingOperation.value = null
  }
}

onMounted(loadStats)
</script>

<style scoped>
.community-card {
  height: 100%;
}

.stat-item {
  text-align: center;
  padding: 8px 4px;
  background: #f5f7fa;
  border-radius: 6px;
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
}

.stat-label {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}
</style>
