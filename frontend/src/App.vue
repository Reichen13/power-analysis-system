<template>
  <el-config-provider :locale="locale">
    <div id="app">
      <el-container style="height: 100vh">
        <el-aside width="220px" style="background-color: #304156">
          <div style="color: white; padding: 20px; font-size: 18px; font-weight: bold; border-bottom: 1px solid #434a50">
            电耗分析系统
          </div>
          <el-menu
            :default-active="$route.path"
            router
            background-color="#304156"
            text-color="#bfcbd9"
            active-text-color="#409EFF"
          >
            <el-menu-item index="/">
              <el-icon><HomeFilled /></el-icon>
              <span>首页</span>
            </el-menu-item>

            <!-- 基础数据管理 -->
            <el-sub-menu index="1">
              <template #title>
                <el-icon><Setting /></el-icon>
                <span>基础数据</span>
              </template>
              <el-menu-item index="/community">
                <el-icon><OfficeBuilding /></el-icon>
                <span>小区管理</span>
              </el-menu-item>
              <el-menu-item index="/meter">
                <el-icon><Odometer /></el-icon>
                <span>电表管理</span>
              </el-menu-item>
              <el-menu-item index="/income">
                <el-icon><Money /></el-icon>
                <span>收入管理</span>
              </el-menu-item>
              <el-menu-item index="/data-management">
                <el-icon><DeleteFilled /></el-icon>
                <span>数据清理</span>
              </el-menu-item>
            </el-sub-menu>

            <!-- 四层分析体系 -->
            <el-sub-menu index="2">
              <template #title>
                <el-icon><DataAnalysis /></el-icon>
                <span>四层分析</span>
              </template>
              <el-menu-item index="/analysis">
                <el-icon><DataLine /></el-icon>
                <span>① 电表分析</span>
              </el-menu-item>
              <el-menu-item index="/community-analysis">
                <el-icon><OfficeBuilding /></el-icon>
                <span>② 小区分析</span>
              </el-menu-item>
              <el-menu-item index="/net-burden">
                <el-icon><TrendCharts /></el-icon>
                <span>③ 净负担分析</span>
              </el-menu-item>
              <el-menu-item index="/standardized-metrics">
                <el-icon><Histogram /></el-icon>
                <span>④ 标准化指标</span>
              </el-menu-item>
            </el-sub-menu>

            <!-- 异常管理 -->
            <el-sub-menu index="3">
              <template #title>
                <el-icon><Warning /></el-icon>
                <span>异常管理</span>
              </template>
              <el-menu-item index="/anomaly-dashboard">
                <el-icon><Odometer /></el-icon>
                <span>异常仪表盘</span>
              </el-menu-item>
              <el-menu-item index="/anomaly-treatment">
                <el-icon><EditPen /></el-icon>
                <span>处理工作台</span>
              </el-menu-item>
              <el-menu-item index="/health-score">
                <el-icon><CircleCheck /></el-icon>
                <span>健康度评分</span>
              </el-menu-item>
            </el-sub-menu>

            <!-- 统计报表 -->
            <el-sub-menu index="4">
              <template #title>
                <el-icon><Document /></el-icon>
                <span>统计报表</span>
              </template>
              <el-menu-item index="/cost-analysis">
                <el-icon><PieChart /></el-icon>
                <span>成本溯源</span>
              </el-menu-item>
              <el-menu-item index="/cost-reduction">
                <el-icon><Management /></el-icon>
                <span>降本建议</span>
              </el-menu-item>
              <el-menu-item index="/report">
                <el-icon><Tickets /></el-icon>
                <span>综合报表</span>
              </el-menu-item>
            </el-sub-menu>
          </el-menu>
        </el-aside>

        <el-container>
          <el-header style="background-color: #fff; box-shadow: 0 1px 4px rgba(0,21,41,.08)">
            <div style="line-height: 60px; font-size: 16px; color: #333">
              {{ pageTitle }}
            </div>
          </el-header>

          <el-main style="background-color: #f0f2f5">
            <router-view />
          </el-main>
        </el-container>
      </el-container>
    </div>
  </el-config-provider>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { 
  HomeFilled, 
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
  CircleCheck, 
  Document, 
  PieChart, 
  Tickets,
  Management 
} from '@element-plus/icons-vue'

const route = useRoute()
const locale = zhCn

const pageTitle = computed(() => {
  const titles = {
    '/': '首页',
    '/community': '小区管理',
    '/meter': '电表管理',
    '/income': '收入管理',
    '/analysis': '① 电表分析',
    '/community-analysis': '② 小区分析',
    '/net-burden': '③ 净负担分析',
    '/standardized-metrics': '④ 标准化指标',
    '/anomaly-dashboard': '异常仪表盘',
    '/anomaly-treatment': '异常处理工作台',
    '/treatment': '异常处理工作台',
    '/health-score': '健康度评分',
    '/cost-analysis': '成本溯源分析',
    '/cost-reduction': '降本增效建议',
    '/report': '综合报表',
    '/data-management': '数据清理'
  }
  return titles[route.path] || '电耗分析系统'
})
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

.el-aside {
  overflow-y: auto;
}

.el-main {
  overflow-y: auto;
}
</style>
