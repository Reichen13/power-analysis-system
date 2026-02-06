<template>
  <div class="import-page">
    <el-card>
      <template #header>
        <span>数据导入</span>
      </template>

      <el-steps :active="currentStep" align-center style="margin-bottom: 40px">
        <el-step title="下载模板" />
        <el-step title="上传文件" />
        <el-step title="预览验证" />
        <el-step title="确认导入" />
      </el-steps>

      <!-- 步骤1: 下载模板 -->
      <div v-if="currentStep === 0" class="step-content">
        <el-alert
          title="导入说明"
          type="info"
          :closable="false"
          style="margin-bottom: 20px"
        >
          <p>1. 请下载Excel模板文件</p>
          <p>2. 按照模板格式填写数据（电表编号、记录日期、用电量、电费金额）</p>
          <p>3. 记录日期格式：yyyy-mm（如：2024-01）</p>
          <p>4. 确保电表编号在系统中已存在</p>
        </el-alert>
        <div style="text-align: center">
          <el-button type="primary" size="large" @click="downloadTemplate" :loading="downloading">
            <el-icon><Download /></el-icon>
            下载导入模板
          </el-button>
          <div style="margin-top: 20px">
            <el-button @click="currentStep = 1">下一步</el-button>
          </div>
        </div>
      </div>

      <!-- 步骤2: 上传文件 -->
      <div v-if="currentStep === 1" class="step-content">
        <div style="text-align: center">
          <el-upload
            ref="uploadRef"
            drag
            :auto-upload="false"
            :limit="1"
            accept=".xlsx,.xls"
            :on-change="handleFileChange"
          >
            <el-icon class="el-icon--upload"><upload-filled /></el-icon>
            <div class="el-upload__text">
              拖拽文件到此处或<em>点击上传</em>
            </div>
            <template #tip>
              <div class="el-upload__tip">
                仅支持 .xlsx 或 .xls 文件
              </div>
            </template>
          </el-upload>
          <div style="margin-top: 20px">
            <el-button @click="currentStep = 0">上一步</el-button>
            <el-button type="primary" @click="previewImport" :disabled="!selectedFile" :loading="uploading">
              预览数据
            </el-button>
          </div>
        </div>
      </div>

      <!-- 步骤3: 预览验证 -->
      <div v-if="currentStep === 2" class="step-content">
        <el-descriptions title="数据概览" :column="3" border style="margin-bottom: 20px">
          <el-descriptions-item label="总行数">{{ previewData.total_rows }}</el-descriptions-item>
          <el-descriptions-item label="成功">
            <el-tag type="success">{{ validationResult.success }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="失败">
            <el-tag type="danger">{{ validationResult.failed }}</el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <el-alert
          v-if="validationResult.errors.length > 0"
          title="发现以下问题"
          type="warning"
          :closable="false"
          style="margin-bottom: 20px"
        >
          <div style="max-height: 200px; overflow-y: auto">
            <p v-for="(error, index) in validationResult.errors" :key="index">{{ error }}</p>
          </div>
        </el-alert>

        <el-table :data="previewData.sample_data" border style="margin-bottom: 20px">
          <el-table-column prop="电表编号" label="电表编号" />
          <el-table-column prop="记录日期" label="记录日期" />
          <el-table-column prop="用电量" label="用电量(kWh)" />
          <el-table-column prop="电费金额" label="电费金额(元)" />
        </el-table>

        <div style="text-align: center">
          <el-button @click="currentStep = 1">重新上传</el-button>
          <el-button
            type="primary"
            @click="currentStep = 3"
            :disabled="validationResult.success === 0"
          >
            确认导入
          </el-button>
        </div>
      </div>

      <!-- 步骤4: 确认导入 -->
      <div v-if="currentStep === 3" class="step-content">
        <div style="text-align: center">
          <el-icon style="font-size: 60px; color: #E6A23C; margin-bottom: 20px">
            <Warning />
          </el-icon>
          <h3>确认导入 {{ validationResult.success }} 条记录？</h3>
          <p style="color: #909399; margin: 20px 0">
            导入后的数据将直接进入分析系统，请确认数据无误
          </p>
          <div style="margin-top: 30px">
            <el-button @click="currentStep = 2">返回预览</el-button>
            <el-button type="primary" @click="confirmImport" :loading="importing">
              确认导入
            </el-button>
          </div>
        </div>
      </div>

      <!-- 导入成功 -->
      <div v-if="currentStep === 4" class="step-content">
        <el-result icon="success" title="导入成功" :sub-title="`成功导入 ${importResult.success} 条记录`">
          <template #extra>
            <el-button type="primary" @click="goToAnalysis">查看分析</el-button>
            <el-button @click="resetImport">继续导入</el-button>
          </template>
        </el-result>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { analysisApi } from '@/api'
import { Download, UploadFilled, Warning } from '@element-plus/icons-vue'

const router = useRouter()
const currentStep = ref(0)
const downloading = ref(false)
const uploading = ref(false)
const importing = ref(false)
const selectedFile = ref(null)
const tempFileName = ref('')
const uploadRef = ref(null)

const previewData = ref({
  total_rows: 0,
  columns: [],
  sample_data: []
})

const validationResult = ref({
  success: 0,
  failed: 0,
  skipped: 0,
  errors: []
})

const importResult = ref({
  success: 0,
  failed: 0
})

const downloadTemplate = async () => {
  downloading.value = true
  try {
    const response = await analysisApi.downloadTemplate()
    const url = window.URL.createObjectURL(new Blob([response]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', '电表数据导入模板.xlsx')
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    ElMessage.success('模板下载成功')
  } catch (error) {
    ElMessage.error('下载失败')
  } finally {
    downloading.value = false
  }
}

const handleFileChange = (file) => {
  selectedFile.value = file.raw
}

const previewImport = async () => {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }

  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)

    const result = await analysisApi.previewImport(formData)

    if (result.success) {
      previewData.value = result.preview
      validationResult.value = result.validation
      tempFileName.value = result.temp_file
      currentStep.value = 2
    } else {
      ElMessage.error(result.message || '预览失败')
    }
  } catch (error) {
    ElMessage.error('上传失败')
  } finally {
    uploading.value = false
  }
}

const confirmImport = async () => {
  importing.value = true
  try {
    const result = await analysisApi.confirmImport({ temp_file: tempFileName.value })

    if (result.success) {
      importResult.value = result.results
      currentStep.value = 4
      ElMessage.success('导入成功')
    } else {
      ElMessage.error(result.message || '导入失败')
    }
  } catch (error) {
    ElMessage.error('导入失败')
  } finally {
    importing.value = false
  }
}

const resetImport = () => {
  currentStep.value = 0
  selectedFile.value = null
  tempFileName.value = ''
  uploadRef.value?.clearFiles()
}

const goToAnalysis = () => {
  router.push('/analysis')
}
</script>

<style scoped>
.import-page {
  padding: 20px;
}

.step-content {
  min-height: 400px;
  padding: 40px 20px;
}
</style>
