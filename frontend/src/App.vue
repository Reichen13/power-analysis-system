<template>
  <el-config-provider :locale="locale">
    <div id="app">
      <el-container style="height: 100vh">
        <el-aside width="200px" style="background-color: #304156">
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
            <el-menu-item index="/community">
              <el-icon><OfficeBuilding /></el-icon>
              <span>小区管理</span>
            </el-menu-item>
            <el-menu-item index="/meter">
              <el-icon><Odometer /></el-icon>
              <span>电表管理</span>
            </el-menu-item>
            <el-menu-item index="/import">
              <el-icon><Upload /></el-icon>
              <span>数据导入</span>
            </el-menu-item>
            <el-sub-menu index="3">
              <template #title>
                <el-icon><Wallet /></el-icon>
                <span>收入与成本</span>
              </template>
              <el-menu-item index="/income">
                <el-icon><Money /></el-icon>
                <span>收入管理</span>
              </el-menu-item>
              <el-menu-item index="/net-burden">
                <el-icon><TrendCharts /></el-icon>
                <span>净负担分析</span>
              </el-menu-item>
            </el-sub-menu>
            <el-sub-menu index="4">
              <template #title>
                <el-icon><DataAnalysis /></el-icon>
                <span>数据分析</span>
              </template>
              <el-menu-item index="/analysis">
                <el-icon><DataLine /></el-icon>
                <span>电表分析</span>
              </el-menu-item>
              <el-menu-item index="/anomaly-dashboard">
                <el-icon><Warning /></el-icon>
                <span>异常仪表盘</span>
              </el-menu-item>
              <el-menu-item index="/health-score">
                <el-icon><TrendCharts /></el-icon>
                <span>健康度评分</span>
              </el-menu-item>
              <el-menu-item index="/standardized-metrics">
                <el-icon><Histogram /></el-icon>
                <span>标准化指标</span>
              </el-menu-item>
            </el-sub-menu>
            <el-menu-item index="/anomaly-treatment">
              <el-icon><EditPen /></el-icon>
              <span>异常处理工作台</span>
            </el-menu-item>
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

const route = useRoute()
const locale = zhCn

const pageTitle = computed(() => {
  const titles = {
    '/': '首页',
    '/community': '小区管理',
    '/meter': '电表管理',
    '/import': '数据导入',
    '/income': '收入管理',
    '/net-burden': '净负担分析',
    '/analysis': '电表分析',
    '/anomaly-dashboard': '异常仪表盘',
    '/health-score': '健康度评分',
    '/standardized-metrics': '标准化指标',
    '/anomaly-treatment': '异常处理工作台'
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
