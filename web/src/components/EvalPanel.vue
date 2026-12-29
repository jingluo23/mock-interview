<script setup>
import { ref, computed } from 'vue'
import { Gauge, FileSearch, Target, Globe, ChevronDown, Quote, Zap } from 'lucide-vue-next'
import { ROUND_LABELS } from '../constants/data.js'
import { personaOf } from '../constants/data.js'
import RadarChart from './RadarChart.vue'
import { fmtDate } from '../utils/format.js'

const props = defineProps({
  session: { type: Object, required: true },
  latestEval: { type: Object, default: null },
  lastDirector: { type: Object, default: null },
  currentRound: { type: Number, default: 0 },
})

const tab = ref('eval')
const showEvidence = ref(false)

const DIMS = [
  { key: 'depth', label: '深度' },
  { key: 'expression', label: '表达' },
  { key: 'match', label: '匹配' },
  { key: 'potential', label: '潜力' },
]

const persona = computed(() => personaOf(props.currentRound))

/** 本轮均分展示（由父组件传入 session 实时计算） */
const roundAvgText = computed(() => {
  const evals = (props.session.evaluations || []).filter((e) => e.round === props.currentRound)
  if (!evals.length) return '—'
  const avg =
    evals.reduce(
      (a, e) => a + (e.scores.depth + e.scores.expression + e.scores.match + e.scores.potential) / 4,
      0
    ) / evals.length
  return Math.round(avg * 10) / 10
})
const currentRoundAvgCls = computed(() => {
  const v = Number(roundAvgText.value)
  if (Number.isNaN(v)) return 'text-stone-400'
  if (v >= 8) return 'text-emerald-600'
  if (v >= 6) return 'text-brand-600'
  return 'text-red-500'
})

const ACTION_LABEL = {
  PROBE: '继续追问',
  NEXT_QUESTION: '切换下一题',
  NEXT_ROUND: '进入下一轮',
  END: '面试收尾',
}

function barCls(v) {
  if (v >= 8) return 'bg-emerald-500'
  if (v >= 6) return 'bg-brand-500'
  return 'bg-red-400'
}

/** 轮末/全场雷达：优先展示报告五维，其次最近完结轮的四维均分 */
const radarDims = computed(() => {
  const s = props.session
  if (s.report) {
    const r = s.report.radar
    return [
      { label: '专业深度', value: r.depth },
      { label: '表达逻辑', value: r.expression },
      { label: '岗位匹配', value: r.match },
      { label: '潜力', value: r.potential },
      { label: '稳定性', value: r.stability },
    ]
  }
  if (!s.roundStats?.length) return null
  const lastRound = s.roundStats[s.roundStats.length - 1].round
  const evals = s.evaluations.filter((e) => e.round === lastRound)
  if (!evals.length) return null
  const avg = (k) =>
    Math.round((evals.reduce((a, e) => a + e.scores[k], 0) / evals.length) * 10) / 10
  return [
    { label: '深度', value: avg('depth') },
    { label: '表达', value: avg('expression') },
    { label: '匹配', value: avg('match') },
    { label: '潜力', value: avg('potential') },
  ]
})
</script>

<template>
  <div class="flex h-full flex-col">
    <!-- Tab 切换 -->
    <div class="flex border-b border-stone-200">
      <button
        v-for="t in [
          { key: 'eval', label: '实时评估', icon: Gauge },
          { key: 'intel', label: '会前情报', icon: FileSearch },
        ]"
        :key="t.key"
        class="flex flex-1 items-center justify-center gap-1.5 py-3 text-sm font-medium transition-colors"
        :class="tab === t.key ? 'border-b-2 border-brand-500 text-brand-700' : 'text-stone-400 hover:text-stone-600'"
        @click="tab = t.key"
      >
        <component :is="t.icon" class="h-4 w-4" />
        {{ t.label }}
      </button>
    </div>

    <!-- ================= 实时评估 ================= -->
    <div v-if="tab === 'eval'" class="flex-1 space-y-4 overflow-y-auto p-4">
      <!-- 当前轮 + 本轮均分 -->
      <div class="flex items-center justify-between">
        <div>
          <p class="text-[11px] text-stone-400">当前轮</p>
          <p class="text-sm font-semibold text-stone-800">
            {{ ROUND_LABELS[currentRound] }} · {{ persona.name }}
          </p>
        </div>
        <div class="text-right">
          <p class="text-[11px] text-stone-400">本轮均分</p>
          <p class="text-xl font-bold tabular-nums" :class="currentRoundAvgCls">
            {{ roundAvgText }}
          </p>
        </div>
      </div>

      <!-- 四维小分 -->
      <div v-if="latestEval" class="space-y-2.5">
        <div v-for="d in DIMS" :key="d.key" class="flex items-center gap-2.5">
          <span class="w-8 shrink-0 text-xs text-stone-500">{{ d.label }}</span>
          <div class="h-2 flex-1 overflow-hidden rounded-full bg-stone-100">
            <div
              class="h-full rounded-full transition-all duration-500"
              :class="barCls(latestEval.scores[d.key])"
              :style="{ width: latestEval.scores[d.key] * 10 + '%' }"
            />
          </div>
          <span class="w-5 text-right text-xs font-semibold tabular-nums text-stone-700">
            {{ latestEval.scores[d.key] }}
          </span>
        </div>

        <!-- 一句话评语 + 折叠的评分依据 -->
        <div class="rounded-lg bg-stone-50 p-3">
          <p class="text-xs leading-relaxed text-stone-600">{{ latestEval.comment }}</p>
          <button
            class="mt-2 flex items-center gap-1 text-[11px] font-medium text-brand-600 hover:text-brand-700"
            @click="showEvidence = !showEvidence"
          >
            <ChevronDown
              class="h-3.5 w-3.5 transition-transform"
              :class="showEvidence ? 'rotate-180' : ''"
            />
            {{ showEvidence ? '收起评分依据' : '展开评分依据' }}
          </button>
          <div v-if="showEvidence" class="mt-2 flex gap-1.5 rounded-md bg-white p-2.5">
            <Quote class="h-3.5 w-3.5 shrink-0 text-brand-400" />
            <p class="text-[11px] leading-relaxed text-stone-500">{{ latestEval.evidence }}</p>
          </div>
        </div>
      </div>
      <div v-else class="rounded-lg border border-dashed border-stone-200 p-4 text-center text-xs text-stone-400">
        回答后，评估官 Agent 会在此给出四维实时评分
      </div>

      <!-- 导演节奏提示 -->
      <div v-if="lastDirector" class="flex items-start gap-2 rounded-lg border border-brand-100 bg-brand-50 p-3">
        <Zap class="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
        <div class="min-w-0">
          <p class="text-xs font-medium text-brand-700">
            面试导演 · {{ ACTION_LABEL[lastDirector.action] || lastDirector.action }}
            <span class="ml-1 inline-flex items-center gap-0.5 align-middle">
              <span
                v-for="i in 5"
                :key="i"
                class="h-1 w-1 rounded-full"
                :class="i <= lastDirector.energy ? 'bg-brand-500' : 'bg-brand-200'"
              />
            </span>
          </p>
          <p class="mt-0.5 text-[11px] leading-relaxed text-brand-600/80">{{ lastDirector.reason }}</p>
        </div>
      </div>

      <!-- 已完成轮次 -->
      <div v-if="session.roundStats?.length" class="space-y-2">
        <p class="text-[11px] font-medium text-stone-400">已完成轮次</p>
        <div
          v-for="rs in session.roundStats"
          :key="rs.round"
          class="flex items-center justify-between rounded-lg border border-stone-200 px-3 py-2"
        >
          <span class="text-xs text-stone-600">{{ rs.label }}（{{ rs.count }} 题作答）</span>
          <span class="text-sm font-semibold tabular-nums text-stone-800">{{ rs.avg }}</span>
        </div>
      </div>

      <!-- 轮末 / 全场雷达 -->
      <div v-if="radarDims" class="pt-1">
        <p class="mb-1 text-[11px] font-medium text-stone-400">
          {{ session.report ? '全场五维雷达' : '最近完结轮四维雷达' }}
        </p>
        <RadarChart :dims="radarDims" :size="230" />
      </div>
    </div>

    <!-- ================= 会前情报 ================= -->
    <div v-else class="flex-1 space-y-4 overflow-y-auto p-4">
      <!-- A1 简历洞察 -->
      <section class="card p-3.5" v-if="session.resumeInsight">
        <p class="mb-2 flex items-center gap-1.5 text-xs font-semibold text-stone-700">
          <FileSearch class="h-3.5 w-3.5 text-brand-500" /> A1 · 简历洞察
        </p>
        <div class="flex flex-wrap gap-1.5">
          <span class="badge bg-stone-100 text-stone-600">{{ session.resumeInsight.basic.years }} 年经验</span>
          <span class="badge bg-stone-100 text-stone-600">{{ session.resumeInsight.basic.education }}</span>
          <span class="badge bg-stone-100 text-stone-600">{{ session.resumeInsight.basic.current_role }}</span>
        </div>
        <div class="mt-2.5 space-y-1">
          <div v-for="ts in session.resumeInsight.tech_stack" :key="ts.domain" class="flex items-center gap-2 text-[11px]">
            <span class="w-10 shrink-0 text-stone-400">{{ ts.domain }}</span>
            <span class="text-stone-600">{{ ts.items.join(' / ') }}</span>
            <span class="badge bg-brand-50 text-brand-600">{{ ts.depth }}</span>
          </div>
        </div>
        <div v-for="p in session.resumeInsight.projects" :key="p.name" class="mt-3 rounded-lg bg-stone-50 p-2.5">
          <p class="text-xs font-medium text-stone-700">{{ p.name }}</p>
          <p v-for="h in p.highlights" :key="h" class="mt-1 flex gap-1.5 text-[11px] text-emerald-700">
            <span class="mt-1 h-1 w-1 shrink-0 rounded-full bg-emerald-400" />{{ h }}
          </p>
          <p v-for="d in p.doubts" :key="d" class="mt-1 flex gap-1.5 text-[11px] text-amber-700">
            <span class="mt-1 h-1 w-1 shrink-0 rounded-full bg-amber-400" />{{ d }}
          </p>
          <p v-for="pp in p.probe_points" :key="pp" class="mt-1 flex gap-1.5 text-[11px] text-brand-700">
            <span class="mt-1 h-1 w-1 shrink-0 rounded-full bg-brand-400" />可能追问：{{ pp }}
          </p>
        </div>
        <div v-if="session.resumeInsight.risk_flags?.length" class="mt-2.5 flex flex-wrap gap-1.5">
          <span
            v-for="f in session.resumeInsight.risk_flags"
            :key="f"
            class="badge border border-red-100 bg-red-50 text-red-500"
            >{{ f }}</span
          >
        </div>
      </section>

      <!-- A2 岗位画像 -->
      <section class="card p-3.5" v-if="session.jdProfile">
        <p class="mb-2 flex items-center gap-1.5 text-xs font-semibold text-stone-700">
          <Target class="h-3.5 w-3.5 text-brand-500" /> A2 · 岗位画像
        </p>
        <div class="flex flex-wrap gap-1.5">
          <span class="badge bg-stone-100 text-stone-600">{{ session.jdProfile.position }}</span>
          <span class="badge bg-stone-100 text-stone-600">{{ session.jdProfile.level_hint }}</span>
          <span class="badge bg-stone-100 text-stone-600">{{ session.jdProfile.business_domain }}</span>
        </div>
        <div class="mt-2.5 space-y-1.5">
          <div v-for="sk in session.jdProfile.hard_skills" :key="sk.item" class="flex items-center gap-2">
            <span class="w-16 shrink-0 text-[11px] text-stone-600">{{ sk.item }}</span>
            <div class="flex flex-1 gap-1">
              <span
                v-for="i in 5"
                :key="i"
                class="h-1.5 flex-1 rounded-sm"
                :class="i <= sk.weight ? 'bg-brand-500' : 'bg-stone-100'"
              />
            </div>
          </div>
        </div>
        <ul class="mt-2.5 space-y-1">
          <li v-for="sig in session.jdProfile.hidden_signals" :key="sig" class="text-[11px] leading-relaxed text-stone-500">
            · {{ sig }}
          </li>
          <li v-for="m in session.jdProfile.must_ask" :key="m" class="text-[11px] font-medium text-brand-600">
            必考：{{ m }}
          </li>
        </ul>
      </section>

      <!-- A3 公司情报卡 -->
      <section class="card p-3.5" v-if="session.companyIntel">
        <p class="mb-2 flex items-center gap-1.5 text-xs font-semibold text-stone-700">
          <Globe class="h-3.5 w-3.5 text-brand-500" /> A3 · 公司情报卡
        </p>
        <dl class="space-y-2 text-[11px] leading-relaxed">
          <div>
            <dt class="text-stone-400">业务</dt>
            <dd class="text-stone-600">{{ session.companyIntel.business }}</dd>
          </div>
          <div>
            <dt class="text-stone-400">技术栈推测</dt>
            <dd class="text-stone-600">{{ session.companyIntel.tech_stack_guess }}</dd>
          </div>
          <div>
            <dt class="text-stone-400">近期动态</dt>
            <dd class="text-stone-600">{{ session.companyIntel.recent_news.join('；') }}</dd>
          </div>
          <div>
            <dt class="text-stone-400">面试口碑</dt>
            <dd class="text-stone-600">{{ session.companyIntel.interview_reputation }}</dd>
          </div>
        </dl>
        <div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
          <a
            v-for="(s, i) in session.companyIntel.sources"
            :key="s"
            :href="s"
            target="_blank"
            rel="noopener"
            class="text-[11px] text-brand-600 underline decoration-brand-300 underline-offset-2 hover:text-brand-700"
            >来源 {{ i + 1 }}</a
          >
          <span class="text-[10px] text-stone-300">检索于 {{ fmtDate(session.companyIntel.searched_at) }}</span>
        </div>
      </section>

      <div v-if="!session.resumeInsight && !session.jdProfile && !session.companyIntel" class="py-8 text-center text-xs text-stone-400">
        会前准备完成后可查看情报
      </div>
    </div>
  </div>
</template>
