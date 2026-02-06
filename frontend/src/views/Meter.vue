<template>
  <div class="meter-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>电表列表</span>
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
            <el-option label="空调" value="空调" />
            <el-option label="充电桩" value="充电桩" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="安装位置" prop="location">
          <el-input v-model="formData.location" placeholder="请输入安装位置" />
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
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi } from '@/api'
import { Plus } from '@element-plus/icons-vue'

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
  is_active: true
})

const rules = {
  meter_no: [{ required: true, message: '请输入电表编号', trigger: 'blur' }],
  community_id: [{ required: true, message: '请选择小区', trigger: 'change' }],
  meter_type: [{ required: true, message: '请选择电表类型', trigger: 'change' }]
}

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
    is_active: true
  }
  dialogVisible.value = true
}

const showEditDialog = (row) => {
  isEdit.value = true
  editId.value = row.id
  dialogTitle.value = '编辑电表'
  formData.value = { ...row }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value.validate()
  if (!valid) return

  try {
    let result
    if (isEdit.value) {
      result = await meterApi.update(editId.value, formData.value)
    } else {
      result = await meterApi.create(formData.value)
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
