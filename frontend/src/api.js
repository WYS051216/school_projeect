// 后端接口封装
const BASE = '/api'

async function request(url, options = {}) {
  const res = await fetch(BASE + url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (res.status === 204) return null
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new Error(data?.detail || '请求失败')
  return data
}

// 文件夹
export const listFolders = (kind = 'note') => request(`/folders?kind=${kind}`)
export const createFolder = (data) =>
  request('/folders', { method: 'POST', body: JSON.stringify(data) })
export const deleteFolder = (id) => request(`/folders/${id}`, { method: 'DELETE' })
export const renameFolder = (id, name) =>
  request(`/folders/${id}`, { method: 'PUT', body: JSON.stringify({ name }) })

// 文档
export const listDocuments = (folderId) => request(`/folders/${folderId}/documents`)
export const listDocumentsRecursive = (folderId) => request(`/folders/${folderId}/documents/recursive`)
export const getDocument = (id) => request(`/documents/${id}`)
export const createDocument = (data) =>
  request('/documents', { method: 'POST', body: JSON.stringify(data) })
export const updateDocument = (id, data) =>
  request(`/documents/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const deleteDocument = (id) => request(`/documents/${id}`, { method: 'DELETE' })
export const searchDocuments = (q) => request(`/search?q=${encodeURIComponent(q)}`)

// 上传整个文件夹（kind + 文件列表[{path, content}]）
export const uploadFolder = (kind, files) =>
  request('/upload-folder', { method: 'POST', body: JSON.stringify({ kind, files }) })

// 能力证据
export const listAbilities = () => request('/abilities')
export const extractAbilities = (documentIds) =>
  request('/extract-abilities', { method: 'POST', body: JSON.stringify({ document_ids: documentIds }) })
export const extractFolderAbilities = (folderId) =>
  request('/extract-folder', { method: 'POST', body: JSON.stringify({ folder_id: folderId }) })
export const createAbility = (data) =>
  request('/abilities', { method: 'POST', body: JSON.stringify(data) })
export const updateAbility = (id, data) =>
  request(`/abilities/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const deleteAbility = (id) => request(`/abilities/${id}`, { method: 'DELETE' })
export const batchDeleteAbilities = (ids) =>
  request('/abilities/batch-delete', { method: 'POST', body: JSON.stringify({ ids }) })
export const batchConfirmAbilities = (ids, confirmed = true) =>
  request('/abilities/batch-confirm', { method: 'POST', body: JSON.stringify({ ids, confirmed }) })
export const generateResumeSkills = (abilityIds, targetPosition) =>
  request('/generate-resume-skills', {
    method: 'POST',
    body: JSON.stringify({ ability_ids: abilityIds, target_position: targetPosition }),
  })
export const generateFullResume = (data) =>
  request('/generate-full-resume', { method: 'POST', body: JSON.stringify(data) })

// 学习任务
export const saveTasks = (tasks) =>
  request('/tasks', { method: 'POST', body: JSON.stringify(tasks) })
export const listTasks = () => request('/tasks')
export const updateTask = (id, data) =>
  request(`/tasks/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const deleteTask = (id) => request(`/tasks/${id}`, { method: 'DELETE' })
export const getDashboardStats = () => request('/dashboard/stats')

// 简历个人信息
export const getResumeProfile = () => request('/resume-profile')
export const saveResumeProfile = (data) =>
  request('/resume-profile', { method: 'PUT', body: JSON.stringify(data) })

// 设置
export const getSettings = () => request('/settings')
export const updateSettings = (data) =>
  request('/settings', { method: 'PUT', body: JSON.stringify(data) })

// 岗位差距分析 / 学习计划（AI）
export const analyzeGap = (jdText, targetPosition = '', forceRefresh = false) =>
  request('/gap-analysis', {
    method: 'POST',
    body: JSON.stringify({
      jd_text: jdText,
      target_position: targetPosition,
      force_refresh: forceRefresh,
    }),
  })
export const listGapAnalyses = (limit = 30) => request(`/gap-analyses?limit=${limit}`)
export const generateStudyPlan = (report, targetPosition = '') =>
  request('/generate-study-plan', {
    method: 'POST',
    body: JSON.stringify({ report, target_position: targetPosition }),
  })

// 资料导出 / 清空
export const exportAllData = () => request('/export-data')
export const deleteAllData = () => request('/all-data', { method: 'DELETE' })

// 笔记问答（扩展）
export const askQuestion = (question, topK = 4) =>
  request('/ask', { method: 'POST', body: JSON.stringify({ question, top_k: topK }) })
export const generateNoteQuiz = (topic = '', count = 3) =>
  request('/generate-quiz', { method: 'POST', body: JSON.stringify({ topic, count }) })
export const gradeNoteQuizAnswer = (question, answer, reference = '') =>
  request('/grade-quiz-answer', {
    method: 'POST',
    body: JSON.stringify({ question, answer, reference }),
  })

// 运行状态
export const getSystemStatus = () => request('/system-status')
export const testModel = () => request('/system-status/test', { method: 'POST' })

// 面试自测
export const createInterview = (data) =>
  request('/interviews', { method: 'POST', body: JSON.stringify(data) })
export const listInterviews = (limit = 30) => request(`/interviews?limit=${limit}`)
export const getInterview = (id) => request(`/interviews/${id}`)
export const nextInterviewQuestion = (id) =>
  request(`/interviews/${id}/next-question`, { method: 'POST' })
export const answerInterviewQuestion = (sessionId, turnId, answer) =>
  request(`/interviews/${sessionId}/turns/${turnId}/answer`, {
    method: 'POST',
    body: JSON.stringify({ answer }),
  })
export const followupInterviewQuestion = (sessionId, turnId) =>
  request(`/interviews/${sessionId}/turns/${turnId}/followup`, { method: 'POST' })
export const completeInterview = (id) =>
  request(`/interviews/${id}/complete`, { method: 'POST' })
