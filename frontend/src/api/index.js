import request from '@/utils/request'

// 小区管理
export const communityApi = {
  list: (params) => request.get('/community/', { params }),
  get: (id) => request.get(`/community/${id}`),
  create: (data) => request.post('/community/', data),
  update: (id, data) => request.put(`/community/${id}`, data),
  delete: (id) => request.delete(`/community/${id}`)
}

// 电表管理
export const meterApi = {
  list: (params) => request.get('/meter/', { params }),
  get: (id) => request.get(`/meter/${id}`),
  create: (data) => request.post('/meter/', data),
  update: (id, data) => request.put(`/meter/${id}`, data),
  toggle: (id) => request.patch(`/meter/${id}/toggle`),  // 快捷启用/停用
  delete: (id) => request.delete(`/meter/${id}`),
  batchCreate: (data) => request.post('/meter/batch', data)
}

// 数据分析
export const analysisApi = {
  downloadTemplate: () => request.get('/analysis/import/template', { responseType: 'blob' }),
  previewImport: (formData) => request.post('/analysis/import/preview', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
  confirmImport: (data) => request.post('/analysis/import/confirm', data),
  analyzeMeter: (id, params) => request.get(`/analysis/meter/${id}`, { params }),
  analyzeCommunity: (id, params) => request.get(`/analysis/community/${id}`, { params }),
  analyzeNetBurden: (id, params) => request.get(`/analysis/net-burden/${id}`, { params }),
  compareNetBurden: (params) => request.get(`/analysis/net-burden/compare`, { params }),
  // 第四层分析：标准化指标
  getStandardizedMetrics: (params) => request.get('/analysis/standardized-metrics', { params }),
  // 导出小区月度报表
  exportMonthlyReport: (params) => request.get('/analysis/export/community-monthly-report', { params, responseType: 'blob' })
}

// 异常处理工作流
export const treatmentApi = {
  list: (params) => request.get('/anomaly-treatments', { params }),        // 无尾斜杠，匹配后端 @bp.route('')
  get: (id) => request.get(`/anomaly-treatments/${id}`),
  update: (id, data) => request.put(`/anomaly-treatments/${id}`, data),
  getStatistics: (params) => request.get('/anomaly-treatments/statistics', { params }),
  getOverdue: (params) => request.get('/anomaly-treatments/overdue', { params }),
  getHistory: (meterId) => request.get(`/anomaly-treatments/history/${meterId}`),
  // 模板管理——独立 Blueprint，url_prefix='/api/treatment-templates'
  getTemplates: (params) => request.get('/treatment-templates', { params }),
  createTemplate: (data) => request.post('/treatment-templates', data)
}

// 综合报表
export const reportApi = {
  generate: (params) => request.get('/report/summary', { params }),
  exportExcel: (params) => request.get('/report/export/excel', { params, responseType: 'blob' })
}

// 收入管理
export const incomeApi = {
  list: (params) => request.get('/income/', { params }),
  get: (id) => request.get(`/income/${id}`),
  create: (data) => request.post('/income/', data),
  update: (id, data) => request.put(`/income/${id}`, data),
  delete: (id) => request.delete(`/income/${id}`),
  getTypes: () => request.get('/income/types'),
  getSummary: (params) => request.get('/income/summary', { params }),
  batchCreate: (data) => request.post('/income/batch', data),
  // 净负担分析API
  getNetBurden: (params) => request.get('/income/net-burden', { params }),
  getAllCommunitiesNetBurden: (params) => request.get('/income/net-burden/all-communities', { params }),
  // Excel导入API
  downloadTemplate: () => request.get('/income/excel/template', { responseType: 'blob' }),
  previewExcelImport: (formData) => request.post('/income/excel/preview', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
  importExcelData: (data) => request.post('/income/excel/import', data)
}
// 成本溯源分析
export const costAnalysisApi = {
  getBreakdown: (params) => request.get('/cost-analysis/breakdown', { params }),
  getTrend: (params) => request.get('/cost-analysis/trend', { params }),
  getNetBurden: (params) => request.get('/cost-analysis/net-burden', { params }),
  getUnitCost: (params) => request.get('/cost-analysis/unit-cost', { params }),
  getRecommendations: (params) => request.get('/cost-analysis/recommendations', { params })
}
