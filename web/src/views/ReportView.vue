<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  Download,
  CheckCircle2,
  AlertTriangle,
  Quote,
  ClipboardList,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-vue-next'
import { useSessionStore } from '../stores/session.js'
import { api } from '../api/http.js'
import RadarChart from '../components/RadarChart.vue'
import { CONCLUSION_STYLE, fmtDateTime } from '../utils/format.js'

const route = useRoute()
const router = useRouter()
const sessionStore = useSessionStore()

const notFound = ref(false)
const activeTab = ref(0)
const waitingReport = ref(false)
let reportTimer = 0

const session = computed(() => sessionStore.getSession(String(route.params.id)))
const report = computed(() => session.value?.report)

const radarDims = computed(() => {
  const r = report.value?.radar
  if (!r) return []
  return [
    { label: '专业深度', value: r.depth },
    { label: '表达逻辑', value: r.expression },
    { label: '岗位匹配', value: r.match },
    { label: '潜力', value: r.potential },
    { label: '稳定性', value: r.stability },
  ]
})

const difficultyLabel = computed(
  () => ({ easy: '轻松', normal: '标准', hard: '高压' }[session.value?.difficulty] || '标准')
)

/* 30 天改进计划勾选状态：localStorage 持久化 */
const PLAN_KEY_PREFIX = 'mock-interview:plan30:'
const checked = ref({})
onMounted(async () => {
  await sessionStore.ensureLoaded()
  const detail = await sessionStore.fetchDetail(String(route.params.id)).catch(() => null)
  if (!detail) {
    notFound.value = true
    return
  }
  // 断线恢复：复盘链未跑完（reviewing 且无报告）→ 触发后端补齐并轮询
  if (detail.stage === 'reviewing' && !detail.report) {
    waitingReport.value = true
    api.finishSession(detail.id).catch(() => {})
    reportTimer = setInterval(async () => {
      const d = await sessionStore.fetchDetail(detail.id).catch(() => null)
      if (d && (d.stage === 'done' || d.report)) {
        clearInterval(reportTimer)
        waitingReport.value = false
      }
    }, 2000)
  }
  try {
    checked.value = JSON.parse(localStorage.getItem(PLAN_KEY_PREFIX + detail.id) || '{}')
  } catch {
    checked.value = {}
  }
})

onBeforeUnmount(() => {
  if (reportTimer) clearInterval(reportTimer)
})

const doneCount = computed(() => Object.values(checked.value).filter(Boolean).length)
function togglePlan(item) {
  checked.value[item.id] = !checked.value[item.id]
  try {
    localStorage.setItem(PLAN_KEY_PREFIX + session.value.id, JSON.stringify(checked.value))
  } catch {
    /* ignore */
  }
}

/* 导出 Markdown */
function exportMarkdown() {
  if (!report.value) return
  const blob = new Blob([report.value.contentMd], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `复盘报告-${session.value.company}-${session.value.position}.md`
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <div v-if="notFound" class="flex flex-1 items-center justify-center p-4">
    <div class="card max-w-sm p-8 text-center">
      <p class="text-sm text-stone-500">报告不存在或会话已被删除</p>
      <router-link to="/history" class="btn-primary mt-4">返回历史记录</router-link>
    </div>
  </div>

  <div v-else-if="session && report" class="mx-auto w-full max-w-5xl flex-1 px-4 py-8">
    <!-- 顶部：标题 + 导出 -->
    <div class="mb-6 flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <button class="btn-ghost !px-2" aria-label="返回" @click="router.push('/history')">
          <ArrowLeft class="h-4 w-4" />
        </button>
        <div>
          <h1 class="text-xl font-bold text-stone-900">复盘报告</h1>
          <p class="text-xs text-stone-400">
            {{ session.company }} · {{ session.position }} ｜ {{ fmtDateTime(session.createdAt) }} ｜
            难度 {{ difficultyLabel }}
          </p>
        </div>
      </div>
      <button class="btn-secondary" @click="exportMarkdown">
        <Download class="h-4 w-4" />
        导出 Markdown
      </button>
    </div>

    <div class="space-y-6">
      <!-- ============ 总评结论卡 ============ -->
      <section class="card grid items-center gap-6 p-6 sm:grid-cols-[auto_1fr] sm:p-8">
        <div class="flex flex-col items-center sm:pr-8">
          <p class="text-xs text-stone-400">综合得分</p>
          <p class="flex items-baseline gap-1">
            <span class="text-6xl font-bold tabular-nums text-stone-900">{{ report.overallScore }}</span>
            <span class="text-sm text-stone-400">/ 10</span>
          </p>
          <span class="badge mt-2 px-3 py-1 text-sm" :class="CONCLUSION_STYLE[report.conclusion]">
            {{ report.conclusion }}
          </span>
          <div class="mt-4 flex gap-2">
            <span
              v-for="rs in report.roundScores"
              :key="rs.round"
              class="badge bg-stone-50 text-stone-600"
            >
              {{ rs.label }} {{ rs.avg }}
            </span>
          </div>
        </div>
        <div class="border-stone-100 sm:border-l sm:pl-8">
          <p class="mb-2 text-xs font-medium text-stone-400">五维雷达（专业深度 / 表达逻辑 / 岗位匹配 / 潜力 / 稳定性）</p>
          <RadarChart :dims="radarDims" :size="280" />
        </div>
      </section>

      <!-- ============ 分轮小结 Tab ============ -->
      <section class="card p-6">
        <div class="mb-4 flex gap-1 rounded-xl bg-stone-100 p-1">
          <button
            v-for="(s, i) in report.roundSummaries"
            :key="s.round"
            class="flex-1 rounded-lg py-2 text-sm font-medium transition-all duration-150"
            :class="activeTab === i ? 'bg-white text-brand-700 shadow-card' : 'text-stone-500 hover:text-stone-700'"
            @click="activeTab = i"
          >
            {{ s.label }}
            <span class="ml-1 text-xs tabular-nums" :class="activeTab === i ? 'text-brand-500' : 'text-stone-400'">
              {{ s.avg }}
            </span>
          </button>
        </div>
        <ul class="space-y-2.5">
          <li
            v-for="(line, i) in report.roundSummaries[activeTab].summary"
            :key="i"
            class="flex items-start gap-2.5 text-sm leading-relaxed text-stone-600"
          >
            <span class="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-brand-400" />
            {{ line }}
          </li>
        </ul>
      </section>

      <!-- ============ 逐题回顾时间线 ============ -->
      <section class="card p-6">
        <h2 class="mb-5 flex items-center gap-2 text-base font-bold text-stone-900">
          <ClipboardList class="h-[18px] w-[18px] text-brand-500" />
          逐题回顾
          <span class="ml-1 text-xs font-normal text-stone-400">（{{ report.questionReviews.length }} 题作答）</span>
        </h2>
        <ol class="space-y-5 border-l-2 border-stone-100 pl-5">
          <li v-for="(q, i) in report.questionReviews" :key="i" class="relative">
            <span class="absolute -left-[27px] top-1.5 flex h-3.5 w-3.5 items-center justify-center rounded-full border-2 border-brand-300 bg-white" />
            <div class="rounded-xl border border-stone-200 p-4">
              <div class="flex flex-wrap items-center gap-2">
                <span class="badge bg-brand-50 text-brand-600">{{ q.roundLabel }} · {{ q.category }}</span>
                <span v-if="q.scores" class="text-[11px] tabular-nums text-stone-400">
                  四维均分
                  {{ ((q.scores.depth + q.scores.expression + q.scores.match + q.scores.potential) / 4).toFixed(1) }}
                </span>
              </div>
              <p class="mt-2.5 text-sm font-semibold leading-relaxed text-stone-800">{{ q.question }}</p>
              <div class="mt-3 space-y-2 text-[13px] leading-relaxed">
                <p class="text-stone-600">
                  <span class="mr-1.5 font-medium text-stone-400">你的回答</span>{{ q.answerExcerpt }}
                </p>
                <p class="text-stone-600">
                  <span class="mr-1.5 font-medium text-stone-400">参考要点</span>{{ q.reference }}
                </p>
                <p class="rounded-lg border-l-4 border-amber-300 bg-amber-50 px-3 py-2 text-amber-800">
                  {{ q.gap }}
                </p>
                <p v-if="q.evidence" class="flex items-start gap-1.5 text-stone-400">
                  <Quote class="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-300" />
                  <span class="text-[12px]">评分依据（引用原文）：{{ q.evidence }}</span>
                </p>
              </div>
            </div>
          </li>
        </ol>
      </section>

      <!-- ============ 优势与短板 ============ -->
      <section class="grid gap-5 md:grid-cols-2">
        <div class="card p-6">
          <h2 class="mb-4 flex items-center gap-2 text-base font-bold text-stone-900">
            <ThumbsUp class="h-[18px] w-[18px] text-emerald-500" />
            优势
          </h2>
          <ul class="space-y-3">
            <li v-for="s in report.strengths" :key="s.label" class="flex items-start gap-2.5">
              <CheckCircle2 class="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
              <div>
                <p class="text-sm font-medium text-stone-800">{{ s.label }} <span class="ml-1 text-xs font-normal tabular-nums text-stone-400">{{ s.value }} 分</span></p>
                <p class="mt-0.5 text-xs leading-relaxed text-stone-500">{{ s.text }}</p>
              </div>
            </li>
          </ul>
        </div>
        <div class="card p-6">
          <h2 class="mb-4 flex items-center gap-2 text-base font-bold text-stone-900">
            <ThumbsDown class="h-[18px] w-[18px] text-amber-500" />
            短板
          </h2>
          <ul class="space-y-3">
            <li v-for="w in report.weaknesses" :key="w.label" class="flex items-start gap-2.5">
              <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
              <div>
                <p class="text-sm font-medium text-stone-800">{{ w.label }} <span class="ml-1 text-xs font-normal tabular-nums text-stone-400">{{ w.value }} 分</span></p>
                <p class="mt-0.5 text-xs leading-relaxed text-stone-500">{{ w.text }}</p>
              </div>
            </li>
          </ul>
        </div>
      </section>

      <!-- ============ 30 天改进计划 ============ -->
      <section class="card p-6">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-base font-bold text-stone-900">30 天改进计划</h2>
          <span class="text-xs tabular-nums text-stone-400">已完成 {{ doneCount }} / {{ report.plan30.length }}</span>
        </div>
        <div class="mb-4 h-1.5 overflow-hidden rounded-full bg-stone-100">
          <div
            class="h-full rounded-full bg-emerald-500 transition-all duration-300"
            :style="{ width: (doneCount / report.plan30.length) * 100 + '%' }"
          />
        </div>
        <ul class="space-y-2">
          <li v-for="p in report.plan30" :key="p.id">
            <button
              class="flex w-full items-start gap-3 rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-stone-50"
              @click="togglePlan(p)"
            >
              <span
                class="mt-0.5 flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded border transition-all duration-150"
                :class="checked[p.id] ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-stone-300 bg-white'"
              >
                <svg v-if="checked[p.id]" viewBox="0 0 12 12" class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 6.5 4.8 9 10 3.2" /></svg>
              </span>
              <span class="text-sm leading-relaxed" :class="checked[p.id] ? 'text-stone-400 line-through' : 'text-stone-700'">
                <span class="mr-1.5 text-xs font-semibold tabular-nums text-brand-500">{{ String(p.order).padStart(2, '0') }}</span>
                {{ p.action }}
              </span>
            </button>
          </li>
        </ul>
      </section>
    </div>
  </div>

  <!-- 复盘报告生成中（reviewing 断线恢复场景） -->
  <div v-else-if="waitingReport" class="flex flex-1 items-center justify-center p-4">
    <div class="card max-w-sm p-8 text-center">
      <p class="text-sm text-stone-500">复盘教练正在生成报告…</p>
      <p class="mt-1 text-xs text-stone-400">基于全量对话与逐题评分，约需数十秒，本页完成后自动展示</p>
    </div>
  </div>

  <!-- 报告未就绪（面试尚未结束） -->
  <div v-else class="flex flex-1 items-center justify-center p-4">
    <div class="card max-w-sm p-8 text-center">
      <p class="text-sm text-stone-500">本场面试尚未结束，暂无复盘报告</p>
      <router-link :to="`/room/${route.params.id}`" class="btn-primary mt-4">返回面试间</router-link>
    </div>
  </div>
</template>
