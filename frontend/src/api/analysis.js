import request from '@/utils/request'

const analysisApi = {
  downloadTemplate: () => request.get('/analysis/import/template', { responseType: 'blob' }),
  previewImport: (formData) => request.post('/analysis/import/preview', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    validateStatus: (status) => status >= 200 && status < 500
  }),
  confirmImport: (data) => request.post('/analysis/import/confirm', data),
  analyzeMeter: (id, params) => request.get(`/analysis/meter/${id}`, { params }),
  analyzeCommunity: (id, params) => request.get(`/analysis/community/${id}`, { params }),
  analyzeNetBurden: (id, params) => request.get(`/analysis/net-burden/${id}`, { params }),
  compareNetBurden: (params) => request.get(`/analysis/net-burden/compare`, { params }),
  // 第四层分析：标准化指标
  getStandardizedMetrics: (params) => request.get('/analysis/standardized-metrics', { params }),
  // 异常电表仪表盘
  getAnomaliesOverview: (params) => request.get('/analysis/anomalies/overview', { params }),
  // 健康度评分
  getMeterHealthScore: (id, params) => request.get(`/analysis/health-score/${id}`, { params }),
  getAllHealthScores: (params) => request.get('/analysis/health-scores', { params }),
  // 数据导出
  exportAnomalyList: (params) => request.get('/analysis/export/anomaly-list', { params, responseType: 'blob' }),
  exportHealthScores: (params) => request.get('/analysis/export/health-scores', { params, responseType: 'blob' }),
  exportStandardizedMetrics: (params) => request.get('/analysis/export/standardized-metrics', { params, responseType: 'blob' }),
  // 异常检测配置
  getAnomalyConfig: () => request.get('/analysis/anomaly-config'),
  updateAnomalyThreshold: (data) => request.put('/analysis/anomaly-config/thresholds', data)
}

export default analysisApi
