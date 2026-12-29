import { defineStore } from 'pinia'
import { useSessionStore } from './session.js'
import { api } from '../api/http.js'
import { postSSE } from '../api/sse.js'
import { personaOf } from '../constants/data.js'
import { speak, disposeSpeech } from '../composables/useSpeech.js'

/**
 * 面试间 store（后端 API + 真实 SSE 驱动）：
 * - init：拉取详情 + 断线恢复（preparing 轮询进度 / reviewing 补报告轮询）；
 * - sendAnswer：POST-SSE 消费 token/evaluation/director/round/report_ready，
 *   流式期间本地乐观渲染候选人消息，done 后 refetch 同步落库结果。
 */
export const useRoomStore = defineStore('room', {
  state: () => ({
    sessionId: null,
    streaming: false,
    streamText: '',
    streamPersonaKey: 'hr',
    latestEval: null,
    lastDirector: null,
    roundTransition: null, // 过场卡片 {round, roundType, interviewer, closing, persona}
    _ctl: null,
    _poller: null,
    initError: '',
  }),
  getters: {
    session() {
      const ss = useSessionStore()
      return ss.getSession(this.sessionId)
    },
    messages() {
      return this.session?.messages || []
    },
    /** 流式渲染时隐藏末尾的面试官消息，避免「先见全文」（refetch 后 streaming 已复位） */
    displayMessages(state) {
      const list = this.messages
      if (state.streaming && list.length && list[list.length - 1].role === 'interviewer') {
        return list.slice(0, -1)
      }
      return list
    },
    currentRound() {
      return this.session?.progress?.roundIndex ?? this.session?.currentRound ?? 0
    },
    stage() {
      return this.session?.stage || 'preparing'
    },
    readonly() {
      return this.session?.stage !== 'interviewing'
    },
    currentPersona() {
      return personaOf(this.currentRound)
    },
    /** 本轮均分（实时评估面板顶部） */
    currentRoundAvg() {
      const evals = (this.session?.evaluations || []).filter((e) => e.round === this.currentRound)
      if (!evals.length) return null
      const avg =
        evals.reduce(
          (a, e) => a + (e.scores.depth + e.scores.expression + e.scores.match + e.scores.potential) / 4,
          0
        ) / evals.length
      return Math.round(avg * 10) / 10
    },
  },
  actions: {
    async init(id) {
      const ss = useSessionStore()
      this.sessionId = id
      this.streaming = false
      this.streamText = ''
      this.latestEval = null
      this.lastDirector = null
      this.roundTransition = null
      this.initError = ''
      await ss.ensureLoaded()
      const detail = await ss.fetchDetail(id).catch((e) => {
        this.initError = e?.message || '会话加载失败'
        return null
      })
      if (!detail) return false
      this.latestEval = detail.evaluations[detail.evaluations.length - 1] || null

      if (detail.stage === 'preparing') this.startPrepPolling(id)
      // 断线恢复：上一次在报告生成前离开 → 触发后端补齐并轮询
      if (detail.stage === 'reviewing' && !detail.report) {
        api.finishSession(id).catch(() => {})
        this.startReportPolling(id)
      }
      return true
    },
    /** 会前进度轮询：2s 拉详情；服务重启导致链路停摆时自动触发 /prepare 续跑 */
    startPrepPolling(id) {
      this.stopPolling()
      const ss = useSessionStore()
      this._poller = setInterval(async () => {
        const d = await ss.fetchDetail(id).catch(() => null)
        if (!d || d.stage !== 'preparing') {
          if (d) {
            this.stopPolling()
            // 准备完成转入面试：朗读面试官开场白
            if (d.stage === 'interviewing') this.speakLast(d)
          }
          return
        }
        const active = d.prepSteps.some((s) => ['running', 'done', 'error'].includes(s.status))
        if (!active) api.prepareSession(id).catch(() => {})
      }, 2000)
    },

    /** 朗读详情里最后一条面试官消息（开场白 / 上一轮收尾） */
    speakLast(detail) {
      const last = [...(detail?.messages || [])].reverse().find((m) => m.role === 'interviewer')
      if (last?.content) speak(last.content, last.agent || 'hr', last.id)
    },
    /** 报告生成轮询（finish 后端异步生成） */
    startReportPolling(id) {
      this.stopPolling()
      const ss = useSessionStore()
      this._poller = setInterval(async () => {
        const d = await ss.fetchDetail(id).catch(() => null)
        if (d && (d.stage === 'done' || d.report)) this.stopPolling()
      }, 2000)
    },
    stopPolling() {
      if (this._poller) {
        clearInterval(this._poller)
        this._poller = null
      }
    },
    dispose() {
      this._ctl?.abort()
      this._ctl = null
      this.stopPolling()
      disposeSpeech()
    },
    showRoundTransition(data) {
      this.roundTransition = { ...data, persona: personaOf(data.round) }
      setTimeout(() => {
        this.roundTransition = null
      }, 2600)
    },
    /**
     * 提交一次回答，消费后端真实 SSE 事件流。
     * @returns {Promise<{reportReady:boolean}>}
     */
    async sendAnswer(text, forceEnd = false) {
      const ss = useSessionStore()
      const session = this.session
      if (!session || session.stage !== 'interviewing' || this.streaming) {
        return { reportReady: false }
      }

      // 乐观渲染：本地先追加候选人消息（done 后 refetch 以服务端为准）
      session.messages.push({
        id: `local-${Date.now()}`,
        round: this.currentRound,
        role: 'candidate',
        content: text,
        createdAt: new Date().toISOString(),
      })

      this.streaming = true
      this.streamText = ''
      this.streamPersonaKey = this.currentPersona.key
      const ctl = new AbortController()
      this._ctl = ctl
      let reportReady = false

      try {
        await postSSE(
          `/sessions/${this.sessionId}/chat`,
          { text, forceEnd },
          {
            evaluation: (d) => {
              this.latestEval = d
            },
            director: (d) => {
              this.lastDirector = d
            },
            round: (d) => {
              this.showRoundTransition(d)
              if (d.roundType) this.streamPersonaKey = d.roundType
            },
            token: (d) => {
              if (d.content) this.streamText += d.content
            },
            report_ready: () => {
              reportReady = true
            },
            error: (d) => {
              console.error('[SSE error]', d?.message)
            },
          },
          ctl.signal
        )
      } catch (e) {
        if (e?.name !== 'AbortError') {
          console.error('面试回合失败：', e)
          throw e
        }
      } finally {
        this._ctl = null
        const d = await ss.fetchDetail(this.sessionId).catch(() => null)
        if (d) this.latestEval = d.evaluations[d.evaluations.length - 1] || this.latestEval
        this.streaming = false
        this.streamText = ''
        // 自动朗读：以落库结果为准取最后一条面试官消息（含换轮/收尾话语）
        const lastInterviewer = [...(d?.messages || [])]
          .reverse()
          .find((m) => m.role === 'interviewer')
        if (lastInterviewer?.content) {
          speak(
            lastInterviewer.content,
            lastInterviewer.agent || this.streamPersonaKey,
            lastInterviewer.id
          )
        }
      }
      return { reportReady }
    },
  },
})
