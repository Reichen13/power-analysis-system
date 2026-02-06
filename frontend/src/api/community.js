import request from '@/utils/request'

const communityApi = {
  list: (params) => request.get('/community/', { params }),
  get: (id) => request.get(`/community/${id}`),
  create: (data) => request.post('/community/', data),
  update: (id, data) => request.put(`/community/${id}`, data),
  delete: (id) => request.delete(`/community/${id}`)
}

export default communityApi
