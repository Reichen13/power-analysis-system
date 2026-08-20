<template>
  <div class="admin-console">
    <section class="admin-header">
      <div>
        <div class="eyebrow">ACCESS & AUDIT</div>
        <h1>账号与操作审计</h1>
        <p>账号只分配完成工作所需的最低权限；审计日志不保存上传原文或业务正文。</p>
      </div>
      <el-button type="primary" @click="createDialogVisible = true">新增账号</el-button>
    </section>

    <el-card shadow="never" class="panel">
      <template #header><div class="panel-title"><strong>本地账号</strong><span>能耗管理员 / 单小区项目经理 / 管理员 / 只读</span></div></template>
      <el-table :data="users" border stripe v-loading="loadingUsers">
        <el-table-column prop="username" label="账号" min-width="130" />
        <el-table-column prop="display_name" label="显示名称" min-width="140" />
        <el-table-column label="角色" width="175">
          <template #default="{ row }">
            <el-select :model-value="row.role" @change="value => updateRole(row, value)" :disabled="row.id === currentUser?.id">
              <el-option label="管理员" value="admin" />
              <el-option label="能耗管理员" value="energy_admin" />
              <el-option label="项目经理" value="project_manager" />
              <el-option label="操作员（兼容）" value="operator" />
              <el-option label="只读" value="viewer" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="授权小区" min-width="180">
          <template #default="{ row }">
            <el-select
              v-if="row.role === 'project_manager'"
              :model-value="row.community_ids?.[0]"
              placeholder="必须选择一个小区"
              @change="value => updateCommunity(row, value)"
            >
              <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
            <span v-else class="unrestricted">{{ row.role === 'viewer' ? '全局只读' : '不限制小区' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-switch
              :model-value="row.is_active"
              active-text="启用"
              inactive-text="停用"
              :disabled="row.id === currentUser?.id"
              @change="value => updateActive(row, value)"
            />
          </template>
        </el-table-column>
        <el-table-column prop="last_login_at" label="最近登录" min-width="180"><template #default="{ row }">{{ row.last_login_at || '尚未登录' }}</template></el-table-column>
        <el-table-column prop="created_at" label="创建时间" min-width="180" />
      </el-table>
    </el-card>

    <el-card shadow="never" class="panel">
      <template #header>
        <div class="panel-title">
          <div><strong>最近写操作</strong><span>仅元数据，不含请求正文</span></div>
          <el-button plain @click="loadAudit">刷新</el-button>
        </div>
      </template>
      <el-table :data="auditLogs" border stripe v-loading="loadingAudit">
        <el-table-column prop="created_at" label="时间" min-width="180" />
        <el-table-column prop="username" label="操作者" width="120" />
        <el-table-column prop="role" label="角色" width="95"><template #default="{ row }">{{ roleLabel(row.role) }}</template></el-table-column>
        <el-table-column prop="method" label="方法" width="85" />
        <el-table-column prop="path" label="接口" min-width="230" show-overflow-tooltip />
        <el-table-column prop="resource_id" label="资源ID" width="100"><template #default="{ row }">{{ row.resource_id || '-' }}</template></el-table-column>
        <el-table-column prop="status_code" label="结果" width="90"><template #default="{ row }"><el-tag :type="row.status_code < 400 ? 'success' : 'danger'">{{ row.status_code }}</el-tag></template></el-table-column>
        <el-table-column prop="request_id" label="请求ID" min-width="240" show-overflow-tooltip />
      </el-table>
      <el-pagination
        v-model:current-page="auditPage"
        :page-size="50"
        :total="auditTotal"
        layout="total, prev, pager, next"
        style="margin-top: 14px; justify-content: flex-end"
        @current-change="loadAudit"
      />
    </el-card>

    <el-dialog v-model="createDialogVisible" title="新增本地账号" width="500px">
      <el-alert title="不要复用个人账号密码；密码不会写入日志或页面回显。" type="warning" :closable="false" style="margin-bottom: 16px" />
      <el-form :model="createForm" label-width="90px">
        <el-form-item label="账号"><el-input v-model="createForm.username" autocomplete="off" /></el-form-item>
        <el-form-item label="显示名称"><el-input v-model="createForm.display_name" /></el-form-item>
        <el-form-item label="角色">
          <el-select v-model="createForm.role" style="width: 100%">
            <el-option label="能耗管理员" value="energy_admin" />
            <el-option label="项目经理（单小区受限）" value="project_manager" />
            <el-option label="只读" value="viewer" />
            <el-option label="管理员" value="admin" />
            <el-option label="操作员（兼容旧账号）" value="operator" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="createForm.role === 'project_manager'" label="授权小区">
          <el-select v-model="createForm.community_id" style="width: 100%" placeholder="必须且只能选择一个小区">
            <el-option v-for="item in communities" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="初始密码"><el-input v-model="createForm.password" type="password" show-password autocomplete="new-password" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="createUser">创建账号</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { authApi, communityApi } from '@/api'

const users = ref([])
const auditLogs = ref([])
const loadingUsers = ref(false)
const loadingAudit = ref(false)
const creating = ref(false)
const createDialogVisible = ref(false)
const auditPage = ref(1)
const auditTotal = ref(0)
const communities = ref([])
const createForm = ref({ username: '', display_name: '', role: 'energy_admin', community_id: null, password: '' })
const currentUser = computed(() => {
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const roleLabel = (role) => ({ admin: '管理员', energy_admin: '能耗管理员', project_manager: '项目经理', operator: '操作员（兼容）', viewer: '只读' }[role] || role)

const loadUsers = async () => {
  loadingUsers.value = true
  try {
    const result = await authApi.listUsers()
    users.value = result.data || []
  } finally { loadingUsers.value = false }
}
const loadAudit = async () => {
  loadingAudit.value = true
  try {
    const result = await authApi.auditLogs({ page: auditPage.value, page_size: 50 })
    auditLogs.value = result.data || []
    auditTotal.value = result.pagination?.total || 0
  } finally { loadingAudit.value = false }
}
const updateRole = async (row, role) => {
  const communityIds = role === 'project_manager' ? [row.community_ids?.[0] || communities.value[0]?.id].filter(Boolean) : []
  const result = await authApi.updateUser(row.id, { role, community_ids: communityIds })
  if (result.success) { Object.assign(row, result.data); ElMessage.success('角色已更新') }
}
const updateCommunity = async (row, communityId) => {
  const result = await authApi.updateUser(row.id, { community_ids: [communityId] })
  if (result.success) { Object.assign(row, result.data); ElMessage.success('授权小区已更新') }
}
const updateActive = async (row, isActive) => {
  const result = await authApi.updateUser(row.id, { is_active: isActive })
  if (result.success) { row.is_active = isActive; ElMessage.success(isActive ? '账号已启用' : '账号已停用') }
}
const createUser = async () => {
  if (!createForm.value.username || !createForm.value.display_name || createForm.value.password.length < 10) {
    ElMessage.warning('请填写账号、显示名称和至少10个字符的密码')
    return
  }
  if (createForm.value.role === 'project_manager' && !createForm.value.community_id) {
    ElMessage.warning('项目经理必须且只能选择一个授权小区')
    return
  }
  creating.value = true
  try {
    const payload = { ...createForm.value, community_ids: createForm.value.role === 'project_manager' ? [createForm.value.community_id] : [] }
    delete payload.community_id
    const result = await authApi.createUser(payload)
    if (result.success) {
      ElMessage.success('账号已创建')
      createDialogVisible.value = false
      createForm.value = { username: '', display_name: '', role: 'energy_admin', community_id: null, password: '' }
      await Promise.all([loadUsers(), loadAudit()])
    }
  } finally { creating.value = false }
}

onMounted(async () => {
  const result = await communityApi.list({ page_size: 200 })
  communities.value = result.data || []
  await Promise.all([loadUsers(), loadAudit()])
})
</script>

<style scoped>
.admin-console { color: #142736; }.admin-header { display: flex; justify-content: space-between; align-items: flex-end; padding: 22px 26px; color: #fff; background: #102532; border-left: 6px solid #167b86; }.eyebrow { color: #72d1d4; font-size: 11px; letter-spacing: .16em; font-weight: 700; }.admin-header h1 { margin: 6px 0; font-size: 27px; }.admin-header p { color: #c7d3db; }.panel { margin-top: 14px; border-radius: 0; }.panel-title { display: flex; justify-content: space-between; align-items: center; }.panel-title div span,.panel-title > span { margin-left: 12px; color: #64748b; font-size: 13px; }
.unrestricted { color: #7b8992; font-size: 12px; }
</style>
