import { createRouter, createWebHistory } from 'vue-router'
import { authApi } from '@/api'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue')
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/MonthlyWorkbench.vue')
  },
  {
    path: '/imports',
    name: 'ImportCenter',
    component: () => import('@/views/ImportCenter.vue'),
    meta: { roles: ['admin', 'energy_admin', 'operator'] }
  },
  {
    path: '/portfolio-dashboard',
    name: 'PortfolioDashboard',
    component: () => import('@/views/OperationsDashboard.vue'),
    meta: { roles: ['admin', 'energy_admin', 'operator', 'viewer'] }
  },
  {
    path: '/pilot-analysis',
    name: 'PilotAnalysis',
    component: () => import('@/views/PilotAnalysis.vue')
  },
  {
    path: '/field-knowledge',
    name: 'FieldKnowledge',
    component: () => import('@/views/FieldKnowledge.vue'),
    meta: { roles: ['admin', 'energy_admin', 'operator', 'project_manager'] }
  },
  {
    path: '/recovery-ledger',
    name: 'RecoveryLedger',
    component: () => import('@/views/RecoveryLedger.vue'),
    meta: { roles: ['admin', 'energy_admin', 'operator'] }
  },
  {
    path: '/community',
    name: 'Community',
    component: () => import('@/views/Community.vue')
  },
  {
    path: '/meter',
    name: 'Meter',
    component: () => import('@/views/Meter.vue')
  },
  {
    path: '/income',
    name: 'Income',
    component: () => import('@/views/Income.vue')
  },
  {
    path: '/net-burden',
    name: 'NetBurden',
    component: () => import('@/views/NetBurden.vue')
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('@/views/Analysis.vue')
  },
  {
    path: '/community-analysis',
    name: 'CommunityAnalysis',
    component: () => import('@/views/CommunityAnalysis.vue')
  },
  {
    path: '/standardized-metrics',
    name: 'StandardizedMetrics',
    component: () => import('@/views/StandardizedMetrics.vue')
  },
  {
    path: '/anomaly-dashboard',
    name: 'AnomalyDashboard',
    component: () => import('@/views/AnomalyDashboard.vue')
  },
  {
    path: '/anomaly-events',
    name: 'AnomalyEvents',
    component: () => import('@/views/AnomalyEvents.vue')
  },
  {
    path: '/health-score',
    name: 'HealthScore',
    component: () => import('@/views/HealthScore.vue')
  },
  {
    path: '/anomaly-treatment',
    name: 'AnomalyTreatment',
    component: () => import('@/views/AnomalyTreatmentWorkbench.vue')
  },
  {
    path: '/treatment',
    name: 'Treatment',
    component: () => import('@/views/AnomalyTreatmentWorkbench.vue')
  },
  {
    path: '/cost-analysis',
    name: 'CostAnalysis',
    component: () => import('@/views/CostAnalysis.vue')
  },
  {
    path: '/cost-reduction',
    name: 'CostReductionRecommendations',
    component: () => import('@/views/CostReductionRecommendations.vue')
  },
  {
    path: '/report',
    name: 'Report',
    component: () => import('@/views/Report.vue')
  },
  {
    path: '/data-management',
    name: 'DataManagement',
    component: () => import('@/views/DataManagement.vue')
  },
  {
    path: '/admin',
    name: 'Admin',
    component: () => import('@/views/Admin.vue'),
    meta: { requiresAdmin: true }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to) => {
  if (to.path === '/login') return true
  try {
    const result = await authApi.me()
    if (!result.data?.auth_required) return to.meta.requiresAdmin ? '/' : true
    if (result.data?.authenticated) {
      sessionStorage.setItem('current_user', JSON.stringify(result.data.user))
      if (to.meta.requiresAdmin && result.data.user?.role !== 'admin') return '/'
      if (to.meta.roles && !to.meta.roles.includes(result.data.user?.role)) return '/'
      if (result.data.user?.role === 'project_manager') {
        const allowed = new Set(['/', '/pilot-analysis', '/field-knowledge', '/anomaly-events'])
        if (!allowed.has(to.path)) return '/pilot-analysis'
      }
      return true
    }
  } catch (error) {
    if (error.response?.status !== 401) throw error
  }
  return { path: '/login', query: { redirect: to.fullPath } }
})

export default router
