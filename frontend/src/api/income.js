import request from '@/utils/request'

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
  getAllCommunitiesNetBurden: (params) => request.get('/income/net-burden/all-communities', { params })
}
