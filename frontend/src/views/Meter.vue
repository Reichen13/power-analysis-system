<template>
  <div class="meter-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>电表管理</span>
          <div>
            <el-select
              v-model="selectedCommunity"
              placeholder="筛选小区"
              clearable
              @change="loadData"
              style="width: 200px; margin-right: 10px"
            >
              <el-option
                v-for="comm in communities"
                :key="comm.id"
                :label="comm.name"
                :value="comm.id"
              />
            </el-select>
            <el-button @click="downloadTemplate">
              <el-icon><Download /></el-icon>
              下载模板
            </el-button>
            <el-button type="warning" @click="showImportDialog">
              <el-icon><Upload /></el-icon>
              Excel导入
            </el-button>
            <el-button type="primary" @click="showAddDialog">
              <el-icon><Plus /></el-icon>
              添加电表
            </el-button>
          </div>
        </div>
      </template>

      <el-table :data="meters" stripe v-loading="loading">
        <el-table-column prop="meter_no" label="电表编号" />
        <el-table-column prop="community_name" label="所属小区" />
        <el-table-column prop="meter_type" label="电表类型" />
        <el-table-column prop="location" label="安装位置" />
        <el-table-column prop="is_active" label="状态">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template #default="{ row }">
            <el-button size="small" @click="showEditDialog(row)">编辑</el-button>
            <el-popconfirm title="确定删除吗？" @confirm="handleDelete(row.id)">
              <template #reference>
                <el-button size="small" type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <el-form :model="formData" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="电表编号" prop="meter_no">
          <el-input v-model="formData.meter_no" placeholder="请输入电表编号" />
        </el-form-item>
        <el-form-item label="所属小区" prop="community_id">
          <el-select v-model="formData.community_id" placeholder="请选择小区" style="width: 100%">
            <el-option
              v-for="comm in communities"
              :key="comm.id"
              :label="comm.name"
              :value="comm.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="电表类型" prop="meter_type">
          <el-select v-model="formData.meter_type" placeholder="请选择类型" style="width: 100%">
            <el-option label="公共照明" value="公共照明" />
            <el-option label="电梯" value="电梯" />
            <el-option label="水泵" value="水泵" />
            <el-option label="消防设备" value="消防设备" />
            <el-option label="配电设备" value="配电设备" />
            <el-option label="空调" value="空调" />
            <el-option label="充电桩" value="充电桩" />
            <el-option label="商业用电" value="商业用电" />
            <el-option label="物业用电" value="物业用电" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="安装位置" prop="location">
          <el-input v-model="formData.location" placeholder="请输入安装位置" />
        </el-form-item>
        <el-divider>精细化管理标签</el-divider>
        <el-form-item label="功能分类">
          <el-select v-model="formData.function_tags" multiple placeholder="请选择功能标签" style="width: 100%">
            <el-option label="照明" value="照明" />
            <el-option label="电梯" value="电梯" />
            <el-option label="水泵" value="水泵" />
            <el-option label="消防" value="消防" />
            <el-option label="空调" value="空调" />
            <el-option label="弱电" value="弱电" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="区域标签">
          <el-select v-model="formData.area_tag" placeholder="请选择区域" style="width: 100%">
            <el-option label="地下室" value="地下室" />
            <el-option label="大堂" value="大堂" />
            <el-option label="园林" value="园林" />
            <el-option label="楼层" value="楼层" />
            <el-option label="商铺" value="商铺" />
            <el-option label="车库" value="车库" />
          </el-select>
        </el-form-item>
        <el-form-item label="控制方式">
          <el-select v-model="formData.control_mode" placeholder="请选择控制方式" style="width: 100%">
            <el-option label="24h常开" value="24h常开" />
            <el-option label="时控" value="时控" />
            <el-option label="感应" value="感应" />
            <el-option label="人工" value="人工" />
          </el-select>
        </el-form-item>
        <el-form-item label="成本属性">
          <el-select v-model="formData.cost_attribute" placeholder="请选择成本属性" style="width: 100%">
            <el-option label="刚性成本" value="刚性成本" />
            <el-option label="可优化" value="可优化" />
            <el-option label="可回收" value="可回收" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注说明" prop="description">
          <el-input v-model="formData.description" type="textarea" placeholder="请输入备注" />
        </el-form-item>
        <el-form-item label="状态" prop="is_active">
          <el-switch v-model="formData.is_active" active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <!-- Excel导入对话框 -->
    <el-dialog v-model="importDialogVisible" title="Excel批量导入用电数据" width="1000px">
      <el-steps :active="importStep" finish-status="success" style="margin-bottom: 20px">
        <el-step title="上传文件" />
        <el-step title="预览数据" />
        <el-step title="导入完成" />
      </el-steps>

      <!-- Step 1: 上传文件 -->
      <div v-if="importStep === 0">
        <el-alert
          title="导入说明"
          type="info"
          :closable="false"
          style="margin-bottom: 20px"
        >
          <p>1. 点击"下载模板"获取Excel导入模板</p>
          <p>2. 按模板格式填写用电数据（支持自动创建小区和电表）</p>
          <p>3. 上传填写好的Excel文件进行导入</p>
          <p style="color: #e6a23c; margin-top: 10px">
            <strong>提示：</strong>系统会根据"用电地址"自动推断电表类型（如电梯、水泵、照明等）
          </p>
        </el-alert>

        <!-- 小区名称输入框（可选） -->
        <el-form :model="importFormData" label-width="100px" style="margin-bottom: 20px">
          <el-form-item label="小区名称">
            <el-input
              v-model="importFormData.community_name"
              placeholder="可选：如果文件中没有小区名称列，请在此输入（如：梅里花苑）"
              clearable
            />
            <template #extra>
              <div style="color: #909399; font-size: 12px; margin-top: 5px">
                提示：供电局格式文件通常没有小区名称列，需要手动指定小区名称
              </div>
            </template>
          </el-form-item>
        </el-form>

        <el-upload
          ref="uploadRef"
          drag
          :auto-upload="false"
          :limit="1"
          :on-change="handleFileChange"
          accept=".xlsx,.xls"
        >
          <el-icon class="el-icon--upload"><upload-filled /></el-icon>
          <div class="el-upload__text">
            拖拽文件到此处或 <em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">仅支持xlsx/xls文件，单次最多上传1个文件</div>
          </template>
        </el-upload>
      </div>

      <!-- Step 2: 预览数据 -->
      <div v-if="importStep === 1">
        <el-alert
          :title="`数据验证完成：共${previewData.total}条，有效${previewData.valid}条，无效${previewData.invalid}条`"
          :type="previewData.invalid > 0 ? 'warning' : 'success'"
          :closable="false"
          style="margin-bottom: 15px"
        />

        <!-- 多Sheet信息提示 -->
        <el-alert
          v-if="previewData.multi_sheet_info?.is_multi_sheet"
          type="info"
          :closable="false"
          style="margin-bottom: 15px"
        >
          <template #title>
            <span>供电局格式文件：已读取 {{ previewData.multi_sheet_info.sheet_count }} 个月份的数据</span>
          </template>
          <div style="margin-top: 5px">
            <strong>小区名称：</strong>{{ previewData.multi_sheet_info.community_name || '未指定' }}
            <span v-if="!previewData.multi_sheet_info.community_name" style="color: #e6a23c; margin-left: 10px">
              ⚠️ 建议返回上一步指定小区名称
            </span>
          </div>
          <div v-if="previewData.merge_info?.merged_records > 0" style="margin-top: 5px">
            <strong>主备表合并：</strong>已自动合并 {{ previewData.merge_info.merged_records }} 条主备表记录
            （原始 {{ previewData.merge_info.original_total }} 条 → 合并后 {{ previewData.merge_info.after_merge_total }} 条）
          </div>
        </el-alert>

        <!-- 新建小区和电表提示 -->
        <div v-if="previewData.new_communities?.length > 0 || previewData.new_meters?.length > 0" style="margin-bottom: 15px">
          <el-alert type="warning" :closable="false">
            <template #title>
              <span>将自动创建以下数据：</span>
            </template>
            <div v-if="previewData.new_communities?.length > 0" style="margin-top: 5px">
              <strong>新小区：</strong>
              <el-tag v-for="comm in previewData.new_communities" :key="comm" size="small" style="margin-right: 5px">
                {{ comm }}
              </el-tag>
            </div>
            <div v-if="previewData.new_meters?.length > 0" style="margin-top: 5px">
              <strong>新电表：</strong>{{ previewData.new_meters.length }} 个
              <el-popover placement="bottom" :width="400" trigger="click">
                <template #reference>
                  <el-button link type="primary" size="small">查看详情</el-button>
                </template>
                <el-table :data="previewData.new_meters" max-height="300" size="small">
                  <el-table-column prop="meter_no" label="编号" width="100" />
                  <el-table-column prop="community" label="小区" width="100" />
                  <el-table-column prop="location" label="位置" />
                  <el-table-column prop="type" label="类型" width="80" />
                </el-table>
              </el-popover>
            </div>
          </el-alert>
        </div>

        <el-table
          :data="previewData.records"
          max-height="400"
          border
          style="width: 100%"
          size="small"
        >
          <el-table-column prop="row_num" label="行号" width="60" align="center" />
          <el-table-column prop="meter_no" label="电表编号" width="100" />
          <el-table-column prop="community_name" label="小区" width="100" />
          <el-table-column prop="location" label="用电地址" width="150" show-overflow-tooltip />
          <el-table-column prop="record_date" label="日期" width="100" />
          <el-table-column prop="consumption" label="电量(kWh)" width="90" align="right">
            <template #default="{ row }">
              {{ row.consumption?.toFixed(2) || '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="amount" label="金额(元)" width="90" align="right">
            <template #default="{ row }">
              {{ row.amount?.toFixed(2) || '-' }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="70" align="center">
            <template #default="{ row }">
              <el-tag :type="row.valid ? 'success' : 'danger'" size="small">
                {{ row.valid ? '有效' : '无效' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="errors" label="错误信息" min-width="180">
            <template #default="{ row }">
              <div v-if="row.errors && row.errors.length > 0" style="color: #f56c6c; font-size: 12px">
                <div v-for="(err, idx) in row.errors" :key="idx">{{ err }}</div>
              </div>
              <span v-else style="color: #67c23a; font-size: 12px">验证通过</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- Step 3: 导入完成 -->
      <div v-if="importStep === 2">
        <el-result
          :icon="importResult.success >= importResult.failed ? 'success' : 'warning'"
          :title="importResult.success >= importResult.failed ? '导入成功！' : '部分导入失败'"
        >
          <template #sub-title>
            <p>成功导入：{{ importResult.success }} 条用电记录</p>
            <p v-if="importResult.skipped > 0" style="color: #909399">
              跳过重复：{{ importResult.skipped }} 条
            </p>
            <p v-if="importResult.failed > 0" style="color: #f56c6c">失败：{{ importResult.failed }} 条</p>
            <p v-if="importResult.meters_created > 0" style="color: #67c23a">
              新建电表：{{ importResult.meters_created }} 个
            </p>
            <p v-if="importResult.communities_created > 0" style="color: #67c23a">
              新建小区：{{ importResult.communities_created }} 个
            </p>
          </template>
          <template #extra>
            <div v-if="importResult.errors && importResult.errors.length > 0" style="max-height: 200px; overflow-y: auto; text-align: left">
              <el-alert type="error" :closable="false" style="margin-top: 20px">
                <template #title>错误详情</template>
                <div v-for="(err, idx) in importResult.errors" :key="idx">
                  {{ err }}
                </div>
              </el-alert>
            </div>
          </template>
        </el-result>
      </div>

      <template #footer>
        <div v-if="importStep === 0">
          <el-button @click="importDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handlePreviewImport" :loading="uploadLoading">
            下一步：预览数据
          </el-button>
        </div>
        <div v-if="importStep === 1">
          <el-button @click="importStep = 0">上一步</el-button>
          <el-button type="primary" @click="handleConfirmImport" :loading="importLoading" :disabled="previewData.valid === 0">
            确认导入 ({{ previewData.valid }}条)
          </el-button>
        </div>
        <div v-if="importStep === 2">
          <el-button type="primary" @click="handleImportComplete">完成</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi, analysisApi } from '@/api'
import { Plus, Download, Upload, UploadFilled } from '@element-plus/icons-vue'

const loading = ref(false)
const meters = ref([])
const communities = ref([])
const selectedCommunity = ref(null)
const dialogVisible = ref(false)
const dialogTitle = ref('添加电表')
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)

const formData = ref({
  meter_no: '',
  community_id: null,
  meter_type: '',
  location: '',
  description: '',
  is_active: true,
  function_tags: [],
  area_tag: '',
  control_mode: '',
  cost_attribute: ''
})

const rules = {
  meter_no: [{ required: true, message: '请输入电表编号', trigger: 'blur' }],
  community_id: [{ required: true, message: '请选择小区', trigger: 'change' }],
  meter_type: [{ required: true, message: '请选择电表类型', trigger: 'change' }]
}

// Excel导入相关
const importDialogVisible = ref(false)
const importStep = ref(0)
const uploadRef = ref(null)
const uploadLoading = ref(false)
const importLoading = ref(false)
const uploadedFile = ref(null)
const importFormData = ref({
  community_name: ''  // 小区名称（可选）
})
const previewData = ref({
  total: 0,
  valid: 0,
  invalid: 0,
  new_communities: [],
  new_meters: [],
  records: [],
  temp_file: '',
  community_name: ''  // 添加小区名称字段
})
const importResult = ref({
  success: 0,
  failed: 0,
  meters_created: 0,
  communities_created: 0,
  errors: []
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

const loadData = async () => {
  loading.value = true
  try {
    const params = selectedCommunity.value ? { community_id: selectedCommunity.value } : {}
    const result = await meterApi.list(params)
    if (result.success) {
      meters.value = result.data
    }
  } catch (error) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const showAddDialog = () => {
  isEdit.value = false
  dialogTitle.value = '添加电表'
  formData.value = {
    meter_no: '',
    community_id: null,
    meter_type: '',
    location: '',
    description: '',
    is_active: true,
    function_tags: [],
    area_tag: '',
    control_mode: '',
    cost_attribute: ''
  }
  dialogVisible.value = true
}

const showEditDialog = (row) => {
  isEdit.value = true
  editId.value = row.id
  dialogTitle.value = '编辑电表'
  formData.value = {
    ...row,
    function_tags: row.function_tags ? row.function_tags.split(',') : []
  }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value.validate()
  if (!valid) return

  try {
    let result
    const submitData = {
      ...formData.value,
      function_tags: formData.value.function_tags.join(',')
    }
    if (isEdit.value) {
      result = await meterApi.update(editId.value, submitData)
    } else {
      result = await meterApi.create(submitData)
    }

    if (result.success) {
      ElMessage.success(result.message || '操作成功')
      dialogVisible.value = false
      loadData()
    } else {
      ElMessage.error(result.message || '操作失败')
    }
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const handleDelete = async (id) => {
  try {
    const result = await meterApi.delete(id)
    if (result.success) {
      ElMessage.success('删除成功')
      loadData()
    } else {
      ElMessage.error(result.message || '删除失败')
    }
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// Excel导入功能
const downloadTemplate = async () => {
  try {
    const response = await analysisApi.downloadTemplate()
    const url = window.URL.createObjectURL(new Blob([response]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', '用电数据导入模板.xlsx')
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('模板下载成功')
  } catch (error) {
    ElMessage.error('模板下载失败')
    console.error(error)
  }
}

const showImportDialog = () => {
  importStep.value = 0
  uploadedFile.value = null
  importFormData.value = { community_name: '' }  // 重置小区名称
  previewData.value = { total: 0, valid: 0, invalid: 0, new_communities: [], new_meters: [], records: [], temp_file: '', community_name: '' }
  importResult.value = { success: 0, failed: 0, meters_created: 0, communities_created: 0, errors: [] }
  importDialogVisible.value = true
}

const handleFileChange = (file) => {
  uploadedFile.value = file.raw
}

const handlePreviewImport = async () => {
  if (!uploadedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }

  uploadLoading.value = true
  try {
    const formDataObj = new FormData()
    formDataObj.append('file', uploadedFile.value)

    // 如果用户输入了小区名称，添加到FormData中
    if (importFormData.value.community_name) {
      formDataObj.append('community_name', importFormData.value.community_name.trim())
    }

    const result = await analysisApi.previewImport(formDataObj)

    if (result.success) {
      previewData.value = result.data
      // 保存小区名称，用于后续导入
      previewData.value.community_name = importFormData.value.community_name || result.data.multi_sheet_info?.community_name || ''
      importStep.value = 1

      if (result.data.invalid > 0) {
        ElMessage.warning(`有${result.data.invalid}条无效数据，请检查`)
      } else {
        ElMessage.success('数据验证通过，可以导入')
      }
    } else {
      ElMessage.error(result.message || '文件解析失败')
    }
  } catch (error) {
    ElMessage.error('文件上传失败')
    console.error(error)
  } finally {
    uploadLoading.value = false
  }
}

const handleConfirmImport = async () => {
  const validRecords = previewData.value.records.filter(r => r.valid)
  if (validRecords.length === 0) {
    ElMessage.warning('没有有效数据可导入')
    return
  }

  importLoading.value = true
  try {
    const result = await analysisApi.confirmImport({
      records: validRecords,
      temp_file: previewData.value.temp_file,
      community_name: previewData.value.community_name  // 传递小区名称
    })

    if (result.success) {
      importResult.value = result.results || result.data || {
        success: validRecords.length,
        failed: 0,
        meters_created: 0,
        communities_created: 0,
        errors: []
      }
      importStep.value = 2

      if (!importResult.value.failed || importResult.value.failed === 0) {
        ElMessage.success('全部导入成功')
      } else {
        ElMessage.warning('部分导入失败，请查看详情')
      }
    } else {
      ElMessage.error(result.message || '导入失败')
    }
  } catch (error) {
    ElMessage.error('导入失败')
    console.error(error)
  } finally {
    importLoading.value = false
  }
}

const handleImportComplete = () => {
  importDialogVisible.value = false
  loadCommunities()  // 重新加载小区（可能有新建的）
  loadData()  // 重新加载电表列表
}

onMounted(() => {
  loadCommunities()
  loadData()
})
</script>

<style scoped>
.meter-page {
  padding: 20px;
}
</style>
