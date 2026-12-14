import axios from 'axios'
const http = axios.create({ baseURL: '/api' })
export const api = {
  projects: () => http.get('/projects').then(r => r.data),
  createProject: (body) => http.post('/projects', body).then(r => r.data),
  functionalCases: (pid) => http.get(`/projects/${pid}/functional-cases`).then(r => r.data),
  functionalCase: (pid, id) => http.get(`/projects/${pid}/functional-cases/${id}`).then(r => r.data),
  apiCases: (pid) => http.get(`/projects/${pid}/api-cases`).then(r => r.data),
  apiCase: (pid, id) => http.get(`/projects/${pid}/api-cases/${id}`).then(r => r.data),
  contracts: (pid) => http.get(`/projects/${pid}/contracts`).then(r => r.data),
  contractDetail: (pid, key) => http.get(`/projects/${pid}/contracts/detail`, { params: { api_key: key } }).then(r => r.data),
  coverage: (pid) => http.get(`/projects/${pid}/coverage`).then(r => r.data),
}
