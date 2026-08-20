import axios from 'axios'
import { ElMessage } from 'element-plus'

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000,
  withCredentials: true
})

// 请求拦截器
request.interceptors.request.use(
  config => {
    const csrfToken = sessionStorage.getItem('csrf_token')
    if (csrfToken && ['post', 'put', 'patch', 'delete'].includes(config.method?.toLowerCase())) {
      config.headers['X-CSRF-Token'] = csrfToken
    }
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  response => {
    const res = response.data
    return res
  },
  error => {
    if (error.response?.status === 401 && !window.location.pathname.startsWith('/login')) {
      sessionStorage.removeItem('csrf_token')
      sessionStorage.removeItem('current_user')
      window.location.assign(`/login?redirect=${encodeURIComponent(window.location.pathname)}`)
    }
    ElMessage.error(error.response?.data?.message || error.message || '请求失败')
    return Promise.reject(error)
  }
)

export default request
