/**
 * 后端 API 封装（原生 fetch，不引入 axios）。
 * 统一响应体 {code, message, data}：code !== 0 抛错；SSE 见 ./sse.js。
 */
const BASE = '/api'

async function request(path, { method = 'GET', body, signal } = {}) {
  let resp
  try {
    resp = await fetch(BASE + path, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    })
  } catch (e) {
    throw new Error('无法连接后端服务（请确认 server 已启动）')
  }
  let payload
  try {
    payload = await resp.json()
  } catch {
    throw new Error(`后端响应异常（HTTP ${resp.status}）`)
  }
  if (payload.code !== 0) throw new Error(payload.message || '请求失败')
  return payload.data
}

export const api = {
  login: (username, password) => request('/auth/login', { method: 'POST', body: { username, password } }),

  // ---- 会话 ----
  createSession: (materials) => request('/sessions', { method: 'POST', body: materials }),
  listSessions: (company) =>
    request(`/sessions${company ? `?company=${encodeURIComponent(company)}` : ''}`),
  getSession: (id) => request(`/sessions/${id}`),
  deleteSession: (id) => request(`/sessions/${id}`, { method: 'DELETE' }),
  getMessages: (id) => request(`/sessions/${id}/messages`),
  prepareSession: (id) => request(`/sessions/${id}/prepare`, { method: 'POST', body: {} }),
  finishSession: (id, text) =>
    request(`/sessions/${id}/finish`, { method: 'POST', body: text ? { text } : {} }),

  // ---- 报告与情报 ----
  getReport: (id) => request(`/sessions/${id}/report`),
  getIntel: (company) => request(`/intel?company=${encodeURIComponent(company)}`),

  // ---- 图片识别（简历/JD 截图 → 多模态大模型）----
  async ocrImage(file, purpose = 'resume') {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('purpose', purpose)
    const resp = await fetch(`${BASE}/ocr`, { method: 'POST', body: fd })
    const payload = await resp.json().catch(() => null)
    if (!payload || payload.code !== 0) throw new Error(payload?.message || '图片识别失败')
    return payload.data.text
  },

  // ---- 语音（百炼 ASR/TTS 走后端代理，API Key 不落前端）----
  async transcribeAudio(file) {
    const fd = new FormData()
    fd.append('file', file)
    const resp = await fetch(`${BASE}/voice/transcribe`, { method: 'POST', body: fd })
    const payload = await resp.json().catch(() => null)
    if (!payload || payload.code !== 0) throw new Error(payload?.message || '语音识别失败')
    return payload.data.text
  },
  async synthesizeSpeech(text, persona) {
    const resp = await fetch(`${BASE}/voice/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, persona }),
    })
    if (!resp.ok) {
      const payload = await resp.json().catch(() => null)
      throw new Error(payload?.message || '语音合成失败')
    }
    return await resp.blob()
  },
}
