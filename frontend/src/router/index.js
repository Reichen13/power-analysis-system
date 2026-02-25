import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/Home.vue')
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
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
