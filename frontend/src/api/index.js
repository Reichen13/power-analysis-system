import request from '@/utils/request'

export const authApi = {
  login: (data) => request.post('/auth/login', data),
  logout: () => request.post('/auth/logout'),
  me: () => request.get('/auth/me'),
  listUsers: () => request.get('/auth/users'),
  createUser: (data) => request.post('/auth/users', data),
  updateUser: (id, data) => request.patch(`/auth/users/${id}`, data),
  auditLogs: (params) => request.get('/auth/audit-logs', { params })
}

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
  options: (params) => request.get('/meter/options', { params }),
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
  // 导出小区月度报表
  exportMonthlyReport: (params) => request.get('/analysis/export/community-monthly-report', { params, responseType: 'blob' })
}

// 可解释异常候选与线下排查闭环
export const anomalyEventApi = {
  scan: (data) => request.post('/anomaly-events/scan', data),
  list: (params) => request.get('/anomaly-events', { params }),
  summary: (params) => request.get('/anomaly-events/summary', { params }),
  get: (id) => request.get(`/anomaly-events/${id}`),
  transition: (id, data) => request.post(`/anomaly-events/${id}/transition`, data)
}

export const operationsDashboardApi = {
  get: (params) => request.get('/operations-dashboard', {
    params,
    validateStatus: (status) => status >= 200 && status < 500
  })
}

export const dataRevisionApi = {
  correctPowerRecord: (id, data) => request.post(`/data-revisions/power-records/${id}`, data, {
    validateStatus: (status) => status >= 200 && status < 500
  }),
  correctIncomeRecord: (id, data) => request.post(`/data-revisions/income-records/${id}`, data, {
    validateStatus: (status) => status >= 200 && status < 500
  }),
  list: (resourceType, resourceId) => request.get(`/data-revisions/${resourceType}/${resourceId}`)
}

// 单小区试点：费用波动、现场知识与规范化代收代付台账
export const pilotAnalysisApi = {
  costVariance: (params) => request.get('/pilot-analysis/cost-variance', { params })
}

export const fieldKnowledgeApi = {
  overview: (params) => request.get('/field-knowledge/overview', { params }),
  createLine: (data) => request.post('/field-knowledge/lines', data),
  updateLine: (id, data) => request.patch(`/field-knowledge/lines/${id}`, data),
  createSupplyGroup: (data) => request.post('/field-knowledge/supply-groups', data),
  updateSupplyGroup: (id, data) => request.patch(`/field-knowledge/supply-groups/${id}`, data),
  createEquipment: (data) => request.post('/field-knowledge/equipment', data),
  updateEquipment: (id, data) => request.patch(`/field-knowledge/equipment/${id}`, data),
  addEquipmentChange: (id, data) => request.post(`/field-knowledge/equipment/${id}/changes`, data),
  recordSwitch: (data) => request.post('/field-knowledge/switch-events', data)
}

export const recoveryLedgerApi = {
  overview: (params) => request.get('/recovery-ledger/overview', { params }),
  customers: (params) => request.get('/recovery-ledger/customers', { params }),
  downloadTemplate: () => request.get('/recovery-ledger/import/template', { responseType: 'blob' }),
  previewImport: (formData) => request.post('/recovery-ledger/import/preview', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    validateStatus: (status) => status >= 200 && status < 500
  }),
  confirmImport: (data) => request.post('/recovery-ledger/import/confirm', data, {
    validateStatus: (status) => status >= 200 && status < 500
  }),
  importBatch: (batchId) => request.get(`/recovery-ledger/import/batches/${batchId}`),
  createCustomer: (data) => request.post('/recovery-ledger/customers', data),
  addCustomerMeter: (customerId, data) => request.post(`/recovery-ledger/customers/${customerId}/meters`, data),
  addReading: (data) => request.post('/recovery-ledger/readings', data),
  addReceivable: (data) => request.post('/recovery-ledger/receivables', data),
  addPayment: (receivableId, data) => request.post(`/recovery-ledger/receivables/${receivableId}/payments`, data),
  reversePayment: (paymentId, data) => request.post(`/recovery-ledger/payments/${paymentId}/reverse`, data, {
    validateStatus: (status) => status >= 200 && status < 500
  })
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

// 代收代付管理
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
    headers: { 'Content-Type': 'multipart/form-data' },
    validateStatus: (status) => status >= 200 && status < 500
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
