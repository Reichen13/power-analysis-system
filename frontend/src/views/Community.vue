<template>
  <div class="community-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>小区列表</span>
          <el-button type="primary" @click="showAddDialog">
            <el-icon><Plus /></el-icon>
            添加小区
          </el-button>
        </div>
      </template>

      <el-table :data="communities" stripe v-loading="loading">
        <el-table-column prop="name" label="小区名称" />
        <el-table-column prop="area" label="管理面积（㎡）" />
        <el-table-column prop="building_type" label="建筑类型" />
        <el-table-column prop="address" label="地址" />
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
        <el-form-item label="小区名称" prop="name">
          <el-input v-model="formData.name" placeholder="请输入小区名称" />
        </el-form-item>
        <el-form-item label="管理面积" prop="area">
          <el-input v-model.number="formData.area" placeholder="请输入管理面积（平方米）">
            <template #append>㎡</template>
          </el-input>
        </el-form-item>
        <el-form-item label="建筑类型" prop="building_type">
          <el-select v-model="formData.building_type" placeholder="请选择建筑类型" style="width: 100%">
            <el-option label="住宅小区" value="住宅小区" />
            <el-option label="商业综合体" value="商业综合体" />
            <el-option label="办公楼宇" value="办公楼宇" />
            <el-option label="工业园区" value="工业园区" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="地址" prop="address">
          <el-input v-model="formData.address" type="textarea" placeholder="请输入地址" />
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
import { communityApi } from '@/api'
import { Plus } from '@element-plus/icons-vue'

const loading = ref(false)
const communities = ref([])
const dialogVisible = ref(false)
const dialogTitle = ref('添加小区')
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)

const formData = ref({
  name: '',
  area: '',
  building_type: '',
  address: ''
})

const rules = {
  name: [{ required: true, message: '请输入小区名称', trigger: 'blur' }],
  area: [
    { required: true, message: '请输入管理面积', trigger: 'blur' },
    { type: 'number', message: '必须为数字', trigger: 'blur' }
  ]
}

const loadData = async () => {
  loading.value = true
  try {
    const result = await communityApi.list()
    if (result.success) {
      communities.value = result.data
    }
  } catch (error) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const showAddDialog = () => {
  isEdit.value = false
  dialogTitle.value = '添加小区'
  formData.value = {
    name: '',
    area: '',
    building_type: '',
    address: ''
  }
  dialogVisible.value = true
}

const showEditDialog = (row) => {
  isEdit.value = true
  editId.value = row.id
  dialogTitle.value = '编辑小区'
  formData.value = { ...row }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value.validate()
  if (!valid) return

  try {
    let result
    if (isEdit.value) {
      result = await communityApi.update(editId.value, formData.value)
    } else {
      result = await communityApi.create(formData.value)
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
    const result = await communityApi.delete(id)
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
  loadData()
})
</script>

<style scoped>
.community-page {
  padding: 20px;
}
</style>
