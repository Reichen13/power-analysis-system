<template>
  <el-config-provider :locale="locale">
    <div id="app">
      <router-view v-if="$route.path === '/login'" />
      <template v-else>
        <el-container class="app-shell">
        <el-aside :width="isNarrow ? '64px' : '220px'" class="app-aside">
          <div class="brand">
            {{ isNarrow ? '能耗' : '电耗分析系统' }}
          </div>
          <el-menu
            :default-active="$route.path"
            :collapse="isNarrow"
            :collapse-transition="false"
            router
            background-color="#304156"
            text-color="#bfcbd9"
            active-text-color="#409EFF"
          >
            <el-menu-item index="/">
              <el-icon><HomeFilled /></el-icon>
              <span>本月工作台</span>
            </el-menu-item>

            <template v-if="isProjectManager">
              <el-menu-item index="/anomaly-events">
                <el-icon><EditPen /></el-icon>
                <span>我的现场待办</span>
              </el-menu-item>
              <el-menu-item index="/field-knowledge">
                <el-icon><Setting /></el-icon>
                <span>线路与现场知识</span>
              </el-menu-item>
              <el-menu-item index="/pilot-analysis">
                <el-icon><TrendCharts /></el-icon>
                <span>本小区费用变化</span>
              </el-menu-item>
            </template>

            <template v-else>
              <el-menu-item v-if="canManageBills" index="/imports">
                <el-icon><UploadFilled /></el-icon>
                <span>统一导入</span>
              </el-menu-item>

              <el-sub-menu index="monthly-work">
                <template #title>
                  <el-icon><TrendCharts /></el-icon>
                  <span>费用与排查</span>
                </template>
                <el-menu-item index="/pilot-analysis">
                  <el-icon><DataAnalysis /></el-icon>
                  <span>费用波动拆解</span>
                </el-menu-item>
                <el-menu-item v-if="canManageRecovery" index="/recovery-ledger">
                  <el-icon><Money /></el-icon>
                  <span>用户抄表与回款</span>
                </el-menu-item>
                <el-menu-item index="/anomaly-events">
                  <el-icon><EditPen /></el-icon>
                  <span>排查闭环</span>
                </el-menu-item>
              </el-sub-menu>

              <el-sub-menu index="advanced">
                <template #title>
                  <el-icon><Document /></el-icon>
                  <span>高级功能</span>
                </template>
                <el-menu-item index="/portfolio-dashboard">
                  <el-icon><OfficeBuilding /></el-icon>
                  <span>多小区运营总览</span>
                </el-menu-item>
                <el-menu-item v-if="canEditFieldKnowledge" index="/field-knowledge">
                  <el-icon><Setting /></el-icon>
                  <span>线路与现场知识</span>
                </el-menu-item>
                <el-menu-item index="/community">
                  <el-icon><OfficeBuilding /></el-icon>
                  <span>小区管理</span>
                </el-menu-item>
                <el-menu-item index="/meter">
                  <el-icon><Odometer /></el-icon>
                  <span>电表管理</span>
                </el-menu-item>
                <el-menu-item v-if="canManageBills" index="/income">
                  <el-icon><Money /></el-icon>
                  <span>历史代收（兼容）</span>
                </el-menu-item>
                <el-menu-item index="/analysis">
                  <el-icon><DataLine /></el-icon>
                  <span>电表分析</span>
                </el-menu-item>
                <el-menu-item index="/community-analysis">
                  <el-icon><OfficeBuilding /></el-icon>
                  <span>小区分析</span>
                </el-menu-item>
                <el-menu-item index="/net-burden">
                  <el-icon><TrendCharts /></el-icon>
                  <span>净负担分析</span>
                </el-menu-item>
                <el-menu-item index="/standardized-metrics">
                  <el-icon><Histogram /></el-icon>
                  <span>标准化指标</span>
                </el-menu-item>
                <el-menu-item index="/cost-analysis">
                  <el-icon><PieChart /></el-icon>
                  <span>成本溯源</span>
                </el-menu-item>
                <el-menu-item index="/report">
                  <el-icon><Tickets /></el-icon>
                  <span>综合报表</span>
                </el-menu-item>
              </el-sub-menu>

              <el-sub-menu v-if="currentUser?.role === 'admin'" index="system-admin">
                <template #title>
                  <el-icon><Setting /></el-icon>
                  <span>系统管理</span>
                </template>
                <el-menu-item index="/admin">
                  <el-icon><Setting /></el-icon>
                  <span>账号与审计</span>
                </el-menu-item>
                <el-menu-item index="/data-management">
                  <el-icon><DeleteFilled /></el-icon>
                  <span>受控数据处理</span>
                </el-menu-item>
              </el-sub-menu>
            </template>
          </el-menu>
        </el-aside>

        <el-container>
          <el-header class="app-header">
            <div class="page-title">{{ pageTitle }}</div>
            <div v-if="currentUser" class="user-summary">
              <span class="user-identity">{{ currentUser.display_name }} · {{ roleLabel }}</span>
              <el-button class="help-button" link type="primary" @click="helpOpen = true">
                <el-icon><QuestionFilled /></el-icon>
                <span>帮助</span>
              </el-button>
              <el-button link type="primary" @click="logout">退出</el-button>
            </div>
          </el-header>

          <el-main class="app-main">
            <router-view />
          </el-main>
        </el-container>
        </el-container>
        <RoleHelpDrawer v-model="helpOpen" :role="currentUser?.role" @navigate="navigateFromHelp" />
      </template>
    </div>
  </el-config-provider>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi } from '@/api'
import RoleHelpDrawer from '@/RoleHelpDrawer.vue'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { 
  HomeFilled,
  UploadFilled,
  Setting, 
  OfficeBuilding, 
  Odometer, 
  Money, 
  DeleteFilled, 
  DataAnalysis, 
  DataLine, 
  TrendCharts, 
  Histogram, 
  Warning, 
  EditPen, 
  Document, 
  PieChart, 
  Tickets,
  QuestionFilled
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const locale = zhCn
const helpOpen = ref(false)
const narrowMedia = window.matchMedia('(max-width: 700px)')
const isNarrow = ref(narrowMedia.matches)
const updateNarrow = (event) => { isNarrow.value = event.matches }

onMounted(() => narrowMedia.addEventListener('change', updateNarrow))
onBeforeUnmount(() => narrowMedia.removeEventListener('change', updateNarrow))

const pageTitle = computed(() => {
  const titles = {
    '/': '本月工作台',
    '/imports': '统一导入中心',
    '/portfolio-dashboard': '多小区运营总览',
    '/pilot-analysis': '试点费用波动拆解',
    '/field-knowledge': '线路、设备与主备切换',
    '/recovery-ledger': '用户抄表、应收与回款',
    '/community': '小区管理',
    '/meter': '电表管理',
    '/income': '代收代付管理',
    '/analysis': '① 电表分析',
    '/community-analysis': '② 小区分析',
    '/net-burden': '③ 净负担分析',
    '/standardized-metrics': '④ 标准化指标',
    '/anomaly-dashboard': '异常仪表盘',
    '/anomaly-events': '异常排查闭环',
    '/anomaly-treatment': '异常处理工作台',
    '/treatment': '异常处理工作台',
    '/health-score': '健康度评分',
    '/cost-analysis': '成本溯源分析',
    '/cost-reduction': '降本增效建议',
    '/report': '综合报表',
    '/data-management': '数据清理',
    '/admin': '账号与操作审计'
  }
  return titles[route.path] || '电耗分析系统'
})

const currentUser = computed(() => {
  route.fullPath
  try { return JSON.parse(sessionStorage.getItem('current_user')) } catch { return null }
})
const isProjectManager = computed(() => currentUser.value?.role === 'project_manager')
const canManageBills = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))
const canEditFieldKnowledge = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator', 'project_manager'].includes(currentUser.value.role))
const canManageRecovery = computed(() => !currentUser.value || ['admin', 'energy_admin', 'operator'].includes(currentUser.value.role))
const roleLabel = computed(() => ({ admin: '管理员', energy_admin: '能耗管理员', project_manager: '项目经理', operator: '操作员（兼容）', viewer: '只读' }[currentUser.value?.role] || '') )
const navigateFromHelp = (path) => {
  const query = {}
  if (route.query.community_id) query.community_id = route.query.community_id
  if (route.query.record_month) query.record_month = route.query.record_month
  router.push({ path, query })
}
const logout = async () => {
  try { await authApi.logout() } finally {
    helpOpen.value = false
    sessionStorage.removeItem('csrf_token')
    sessionStorage.removeItem('current_user')
    router.replace('/login')
  }
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

#app {
  height: 100vh;
  overflow: hidden;
}

.app-shell { height: 100vh; }
.app-aside { background-color: #304156; transition: width .18s ease; }
.brand { min-height: 61px; padding: 20px 12px; color: #fff; border-bottom: 1px solid #434a50; font-size: 18px; font-weight: 700; text-align: center; white-space: nowrap; overflow: hidden; }
.app-header { display: flex; align-items: center; justify-content: space-between; background: #fff; box-shadow: 0 1px 4px rgba(0,21,41,.08); }
.page-title { color: #333; font-size: 16px; }
.user-summary { display: flex; align-items: center; gap: 12px; color: #64748b; font-size: 13px; }
.help-button { font-weight: 700; }
.help-button .el-icon { margin-right: 4px; }
.app-main { background-color: #f0f2f5; }

.el-aside {
  overflow-y: auto;
}

.el-main {
  overflow-y: auto;
}

@media (max-width: 700px) {
  .brand { padding: 20px 4px; font-size: 15px; }
  .app-header { padding: 0 12px; }
  .page-title { font-size: 14px; }
  .user-identity { display: none; }
  .user-summary { gap: 5px; }
  .app-main { padding: 10px; }
  .el-drawer { width: 100% !important; max-width: 100% !important; }
  .el-dialog { width: calc(100% - 20px) !important; max-width: calc(100% - 20px) !important; }
}
</style>
