<template>
  <div class="login-shell">
    <div class="login-aside">
      <div class="eyebrow">PROPERTY ENERGY CONTROL</div>
      <h1>电费能耗分析系统</h1>
      <p>月度账单、代收代付、异常候选和现场整改，统一保留来源与操作轨迹。</p>
      <div class="boundary">系统提示的是排查候选，不以算法结果直接认定责任。</div>
    </div>
    <el-card class="login-card" shadow="never">
      <h2>{{ isPublicDemo ? '公开演示登录' : '本地账号登录' }}</h2>
      <p class="hint">
        {{ isPublicDemo ? '全部名称、表号、电量、电费和排查证据均为虚构数据。' : '账号由系统管理员在本机创建，不调用外部账号服务。' }}
      </p>
      <div v-if="isPublicDemo" class="demo-panel">
        <strong>选择角色，一键进入只读演示</strong>
        <p>可浏览费用拆解、主备组合、用户回款和排查证据；不能上传、改账、删数或改变工单状态，数据会在冷启动时重置。</p>
        <div class="demo-actions">
          <el-button
            v-for="account in demoAccounts"
            :key="account.username"
            :loading="loading && activeDemoAccount === account.username"
            :disabled="loading"
            @click="enterDemo(account)"
          >
            {{ account.label }}
          </el-button>
        </div>
      </div>
      <el-form :model="form" @submit.prevent="submit">
        <el-form-item label="用户名" label-position="top">
          <el-input v-model="form.username" autocomplete="username" autofocus />
        </el-form-item>
        <el-form-item label="密码" label-position="top">
          <el-input v-model="form.password" type="password" show-password autocomplete="current-password" @keyup.enter="submit" />
        </el-form-item>
        <el-button type="primary" :loading="loading" style="width: 100%" @click="submit">登录</el-button>
      </el-form>
      <div v-if="!isPublicDemo" class="setup-note">首次使用请由管理员在后端运行 <code>python backend/scripts/create_admin.py --username admin</code></div>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const activeDemoAccount = ref('')
const form = reactive({ username: '', password: '' })
const isPublicDemo = import.meta.env.VITE_PUBLIC_DEMO === 'true'
const demoAccounts = [
  { label: '能耗管理员', username: 'demo_energy', password: 'Energy-Demo-2026!' },
  { label: '项目经理', username: 'demo_pm', password: 'Project-Demo-2026!' },
  { label: '只读边界', username: 'demo_viewer', password: 'Viewer-Demo-2026!' }
]

const enterDemo = async (account) => {
  activeDemoAccount.value = account.username
  form.username = account.username
  form.password = account.password
  await submit()
}

const submit = async () => {
  if (!form.username || !form.password) { ElMessage.warning('请输入用户名和密码'); return }
  loading.value = true
  try {
    const result = await authApi.login(form)
    if (result.success) {
      sessionStorage.setItem('csrf_token', result.data.csrf_token)
      sessionStorage.setItem('current_user', JSON.stringify(result.data.user))
      ElMessage.success('登录成功')
      router.replace(String(route.query.redirect || '/'))
    }
  } finally { loading.value = false; activeDemoAccount.value = '' }
}
</script>

<style scoped>
.login-shell { position: fixed; inset: 0; z-index: 9999; display: grid; grid-template-columns: minmax(360px, 1.2fr) minmax(360px, .8fr); background: #e9eef1; }
.login-aside { display: flex; flex-direction: column; justify-content: center; padding: 8vw; color: white; background: linear-gradient(145deg, #0c202c, #163947); border-right: 7px solid #d97706; }
.eyebrow { color: #f3b45c; letter-spacing: .18em; font-size: 12px; font-weight: 700; }
.login-aside h1 { margin: 14px 0; font-size: clamp(32px, 4vw, 56px); line-height: 1.12; }
.login-aside p { max-width: 620px; color: #c6d4dc; font-size: 17px; line-height: 1.8; }
.boundary { max-width: 620px; margin-top: 28px; padding: 14px 16px; border-left: 3px solid #f3b45c; background: rgba(0,0,0,.18); color: #e6edf1; }
.login-card { align-self: center; width: min(420px, calc(100% - 64px)); margin: auto; padding: 20px; border-radius: 0; border-top: 5px solid #167b86; }
.login-card h2 { margin: 0 0 8px; }.hint { margin-bottom: 24px; color: #64748b; line-height: 1.6; }
.demo-panel { margin: 0 0 22px; padding: 14px; border-left: 3px solid #167b86; background: #edf6f6; color: #24485a; }
.demo-panel p { margin: 7px 0 12px; color: #516b76; font-size: 13px; line-height: 1.6; }
.demo-actions { display: flex; flex-wrap: wrap; gap: 8px; }.demo-actions .el-button { margin: 0; }
.setup-note { margin-top: 22px; padding: 12px; background: #f4f6f7; color: #64748b; font-size: 12px; line-height: 1.6; }.setup-note code { word-break: break-all; color: #24485a; }
@media (max-width: 800px) { .login-shell { grid-template-columns: 1fr; }.login-aside { display: none; } }
</style>
