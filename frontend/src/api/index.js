import axios from 'axios'
const http = axios.create({ baseURL: '/api' })
export const api = {
  health: () => http.get('/health').then(r => r.data),
  projects: () => http.get('/projects').then(r => r.data),
  createProject: (body) => http.post('/projects', body).then(r => r.data),
  functionalCases: (pid) => http.get(`/projects/${pid}/functional-cases`).then(r => r.data),
  functionalCase: (pid, id) => http.get(`/projects/${pid}/functional-cases/${id}`).then(r => r.data),
  apiCases: (pid) => http.get(`/projects/${pid}/api-cases`).then(r => r.data),
  apiCase: (pid, id) => http.get(`/projects/${pid}/api-cases/${id}`).then(r => r.data),
  contracts: (pid) => http.get(`/projects/${pid}/contracts`).then(r => r.data),
  contractDetail: (pid, key) => http.get(`/projects/${pid}/contracts/detail`, { params: { api_key: key } }).then(r => r.data),
  coverage: (pid) => http.get(`/projects/${pid}/coverage`).then(r => r.data),
  // M2 对话 / 草案 / 需求
  conversations: (pid) => http.get(`/projects/${pid}/conversations`).then(r => r.data),
  createConversation: (body) => http.post('/conversations', body).then(r => r.data),
  conversation: (cid) => http.get(`/conversations/${cid}`).then(r => r.data),
  patchConversation: (cid, body) => http.patch(`/conversations/${cid}`, body).then(r => r.data),
  sendMessage: (cid, content) => http.post(`/conversations/${cid}/messages`, { content }).then(r => r.data),
  confirmPlan: (cid) => http.post(`/conversations/${cid}/confirm-plan`).then(r => r.data),
  cancelPlan: (cid) => http.post(`/conversations/${cid}/cancel-plan`).then(r => r.data),
  draft: (did) => http.get(`/drafts/${did}`).then(r => r.data),
  editDraft: (did, body) => http.put(`/drafts/${did}`, body).then(r => r.data),
  adoptDraft: (did, confirmWarnings) => http.post(`/drafts/${did}/adopt`, { confirm_warnings: !!confirmWarnings }).then(r => r.data),
  discardDraft: (did) => http.post(`/drafts/${did}/discard`).then(r => r.data),
  uploadRequirement: (pid, file) => {
    const fd = new FormData(); fd.append('file', file)
    return http.post(`/projects/${pid}/requirements`, fd).then(r => r.data)
  },
  requirements: (pid) => http.get(`/projects/${pid}/requirements`).then(r => r.data),
  // M3 环境 / 执行 / 报告 / 失败分析
  environments: (pid) => http.get(`/projects/${pid}/environments`).then(r => r.data),
  createEnvironment: (pid, body) => http.post(`/projects/${pid}/environments`, body).then(r => r.data),
  updateEnvironment: (pid, eid, body) => http.put(`/projects/${pid}/environments/${eid}`, body).then(r => r.data),
  deleteEnvironment: (pid, eid) => http.delete(`/projects/${pid}/environments/${eid}`).then(r => r.data),
  execute: (pid, body) => http.post(`/projects/${pid}/executions`, body).then(r => r.data),
  executions: (pid, acId) => http.get(`/projects/${pid}/executions`, { params: acId ? { api_case_id: acId } : {} }).then(r => r.data),
  execution: (eid) => http.get(`/executions/${eid}`).then(r => r.data),
  analyzeExecution: (eid) => http.post(`/executions/${eid}/analyze`).then(r => r.data),
  functions: (pid) => http.get(pid ? `/projects/${pid}/functions` : '/functions').then(r => r.data),
  // M5 批量并发 / 导出 / 审计 / 备份 / 依赖图
  createBatch: (pid, body) => http.post(`/projects/${pid}/execution-batches`, body).then(r => r.data),
  batches: (pid) => http.get(`/projects/${pid}/execution-batches`).then(r => r.data),
  batch: (pid, bid) => http.get(`/projects/${pid}/execution-batches/${bid}`).then(r => r.data),
  exportFunctionalCases: (pid, format) => `/api/projects/${pid}/functional-cases/export?format=${format}`,
  auditLogs: (pid) => http.get(`/projects/${pid}/audit-logs`).then(r => r.data),
  dependencies: (pid) => http.get(`/projects/${pid}/dependencies`).then(r => r.data),
  backups: () => http.get('/backups').then(r => r.data),
  // M4 契约同步 / 变更传导
  apifoxServices: (pid) => http.get(`/projects/${pid}/apifox-services`).then(r => r.data),
  saveApifoxServices: (pid, services) => http.put(`/projects/${pid}/apifox-services`, { services }).then(r => r.data),
  syncContracts: (pid, service) => http.post(`/projects/${pid}/contracts/sync`, { service: service || null }).then(r => r.data),
  detectContracts: (pid) => http.post(`/projects/${pid}/contracts/detect`).then(r => r.data),
  contractSyncs: (pid) => http.get(`/projects/${pid}/contract-syncs`).then(r => r.data),
  impacts: (pid, status) => http.get(`/projects/${pid}/impacts`, { params: status ? { status } : {} }).then(r => r.data),
  impactSyncDraft: (pid, iid) => http.post(`/projects/${pid}/impacts/${iid}/sync-draft`).then(r => r.data),
  impactAck: (pid, iid) => http.post(`/projects/${pid}/impacts/${iid}/ack`).then(r => r.data),
  impactIgnore: (pid, iid) => http.post(`/projects/${pid}/impacts/${iid}/ignore`).then(r => r.data),
}
