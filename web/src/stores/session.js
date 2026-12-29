import { defineStore } from 'pinia'
import { api } from '../api/http.js'

/**
 * 会话 store（后端 API 驱动）：
 * - sessions：列表概要（含 report 概要与计数）；
 * - details：会话详情缓存（RoomView / ReportView 全量数据源）。
 */
export const useSessionStore = defineStore('session', {
  state: () => ({
    sessions: [],
    loaded: false,
    loading: false,
    details: {},
  }),
  getters: {
    sortedSessions: (s) => [...s.sessions].sort((a, b) => b.createdAt.localeCompare(a.createdAt)),
  },
  actions: {
    async ensureLoaded() {
      if (this.loaded || this.loading) return
      this.loading = true
      try {
        await this.refresh()
        this.loaded = true
      } finally {
        this.loading = false
      }
    },
    async refresh() {
      this.sessions = await api.listSessions()
    },
    /** 详情优先；未加载过详情时回退列表概要（SetupView 再来一次等场景需 fetchDetail 拿材料） */
    getSession(id) {
      return this.details[id] || this.sessions.find((s) => s.id === String(id)) || null
    },
    async fetchDetail(id) {
      const detail = await api.getSession(id)
      this.details[id] = detail
      const idx = this.sessions.findIndex((s) => s.id === String(id))
      if (idx >= 0) {
        this.sessions[idx] = {
          ...this.sessions[idx],
          stage: detail.stage,
          currentRound: detail.currentRound,
          updatedAt: detail.updatedAt,
          messageCount: detail.messages.length,
          evaluationCount: detail.evaluations.length,
          report: detail.report,
        }
      }
      return detail
    },
    /** 创建会话：返回后端 session id（会前链由后端后台执行） */
    async createSession(materials) {
      const data = await api.createSession(materials)
      await this.refresh()
      return data.id
    },
    async deleteSession(id) {
      await api.deleteSession(id)
      delete this.details[id]
      await this.refresh()
    },
  },
})
