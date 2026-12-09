import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('autominutes_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/api/auth/login')) {
      localStorage.removeItem('autominutes_token')
      window.dispatchEvent(new Event('autominutes:unauthorized'))
    }
    return Promise.reject(error)
  },
)

export function extractErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
  }
  return err?.message || fallback
}

export function getTokenQueryUrl(path) {
  const token = localStorage.getItem('autominutes_token') || ''
  const sep = path.includes('?') ? '&' : '?'
  return `${API_BASE_URL}${path}${sep}token=${encodeURIComponent(token)}`
}

export const authApi = {
  register: (data) => api.post('/api/auth/register', data).then((r) => r.data),
  login: (data) => api.post('/api/auth/login', data).then((r) => r.data),
  me: () => api.get('/api/auth/me').then((r) => r.data),
  logout: () => api.post('/api/auth/logout').then((r) => r.data),
}

export const workspacesApi = {
  list: () => api.get('/api/workspaces').then((r) => r.data),
  create: (data) => api.post('/api/workspaces', data).then((r) => r.data),
}

export const meetingsApi = {
  list: (params = {}) => api.get('/api/meetings', { params }).then((r) => r.data),
  create: (data) => api.post('/api/meetings', data).then((r) => r.data),
  get: (id) => api.get(`/api/meetings/${id}`).then((r) => r.data),
  update: (id, data) => api.patch(`/api/meetings/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/meetings/${id}`),
  uploadFiles: (id, files, onUploadProgress) => {
    const form = new FormData()
    files.forEach((file) => form.append('files', file))
    return api
      .post(`/api/meetings/${id}/files`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
        timeout: 300000,
      })
      .then((r) => r.data)
  },
  deleteFile: (meetingId, fileId) => api.delete(`/api/meetings/${meetingId}/files/${fileId}`),
  process: (id) => api.post(`/api/meetings/${id}/process`).then((r) => r.data),
  status: (id) => api.get(`/api/meetings/${id}/status`).then((r) => r.data),
  regenerate: (id, data) => api.post(`/api/meetings/${id}/regenerate`, data).then((r) => r.data),
  addDecision: (id, data) => api.post(`/api/meetings/${id}/decisions`, data).then((r) => r.data),
  updateDecision: (id, decisionId, data) => api.patch(`/api/meetings/${id}/decisions/${decisionId}`, data).then((r) => r.data),
  deleteDecision: (id, decisionId) => api.delete(`/api/meetings/${id}/decisions/${decisionId}`),
  addActionItem: (id, data) => api.post(`/api/meetings/${id}/action-items`, data).then((r) => r.data),
  updateActionItem: (id, itemId, data) => api.patch(`/api/meetings/${id}/action-items/${itemId}`, data).then((r) => r.data),
  addQuestion: (id, data) => api.post(`/api/meetings/${id}/questions`, data).then((r) => r.data),
  updateQuestion: (id, qId, data) => api.patch(`/api/meetings/${id}/questions/${qId}`, data).then((r) => r.data),
  addRisk: (id, data) => api.post(`/api/meetings/${id}/risks`, data).then((r) => r.data),
  updateRisk: (id, rId, data) => api.patch(`/api/meetings/${id}/risks/${rId}`, data).then((r) => r.data),
}

export const tasksApi = {
  list: (params = {}) => api.get('/api/tasks', { params }).then((r) => r.data),
  stats: () => api.get('/api/tasks/stats').then((r) => r.data),
  update: (taskId, data) => api.patch(`/api/tasks/${taskId}`, data).then((r) => r.data),
  remove: (taskId) => api.delete(`/api/tasks/${taskId}`),
}

export const outputsApi = {
  listByMeeting: (meetingId) => api.get(`/api/outputs/meetings/${meetingId}`).then((r) => r.data),
  preview: (meetingId, data) => api.post(`/api/outputs/meetings/${meetingId}/preview`, data).then((r) => r.data),
  generate: (meetingId, data) => api.post(`/api/outputs/meetings/${meetingId}/generate`, data, { timeout: 240000 }).then((r) => r.data),
  remove: (outputId) => api.delete(`/api/outputs/${outputId}`),
  downloadBlob: (outputId) => api.get(`/api/outputs/${outputId}/download`, { responseType: 'blob' }).then((r) => r.data),
}

export const assistantApi = {
  ask: (data) => api.post('/api/assistant/ask', data).then((r) => r.data),
  history: (meetingId) => api.get('/api/assistant/history', { params: meetingId ? { meeting_id: meetingId } : {} }).then((r) => r.data),
  clearHistory: (meetingId) => api.delete('/api/assistant/history', { params: meetingId ? { meeting_id: meetingId } : {} }),
}

export const analyticsApi = {
  overview: () => api.get('/api/analytics/overview').then((r) => r.data),
}

export const notificationsApi = {
  list: () => api.get('/api/notifications').then((r) => r.data),
  markRead: (id) => api.patch(`/api/notifications/${id}/read`).then((r) => r.data),
  markAllRead: () => api.post('/api/notifications/read-all').then((r) => r.data),
}

export const settingsApi = {
  get: () => api.get('/api/settings').then((r) => r.data),
  update: (data) => api.patch('/api/settings', data).then((r) => r.data),
  storage: () => api.get('/api/settings/storage').then((r) => r.data),
  deleteAccount: () => api.delete('/api/settings/account'),
}
