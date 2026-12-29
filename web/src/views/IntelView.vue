<script setup>
import { ref } from 'vue'
import {
  Search,
  Loader2,
  Check,
  CircleDashed,
  Briefcase,
  Cpu,
  Newspaper,
  MessagesSquare,
  ExternalLink,
  ArrowRight,
  Database,
  Globe,
} from 'lucide-vue-next'
import { INTEL_DIMENSIONS } from '../constants/data.js'
import { api } from '../api/http.js'
import { fmtDateTime } from '../utils/format.js'

/**
 * 公司情报页：GET /api/intel?company= —— 后端 A3 情报调研（两级缓存：Redis 24h → MySQL 24h → 联网检索）。
 * 请求期间播放四组维度调研动画；fromCache 由后端响应驱动。
 */
const keyword = ref('')
const searching = ref(false)
const stepIndex = ref(-1)
const card = ref(null)
const fromCache = ref(false)
const provider = ref('')
const searchedCompany = ref('')
const searchError = ref('')

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function search(companyName) {
  const company = String(companyName ?? keyword.value).trim()
  if (!company || searching.value) return
  keyword.value = company
  searchError.value = ''
  searching.value = true
  card.value = null
  fromCache.value = false
  provider.value = ''
  searchedCompany.value = company

  // 后端调研与前端四维动画并行：命中缓存秒回，未命中等待联网检索
  const pending = api.getIntel(company).catch((e) => {
    searchError.value = e?.message || '情报调研失败'
    return null
  })
  for (let i = 0; i < INTEL_DIMENSIONS.length && !searchError.value; i++) {
    stepIndex.value = i
    await sleep(650 + Math.random() * 250)
  }
  const data = await pending
  stepIndex.value = -1
  searching.value = false
  if (data?.card) {
    card.value = data.card
    fromCache.value = !!data.fromCache
    provider.value = data.provider || ''
  }
}

function stepStatus(i) {
  if (i < stepIndex.value) return 'done'
  if (i === stepIndex.value) return 'running'
  return 'pending'
}
</script>

<template>
  <div class="mx-auto w-full max-w-3xl flex-1 px-4 py-10">
    <!-- 页头 -->
    <div class="mb-8">
      <h1 class="text-2xl font-bold text-stone-900">公司情报</h1>
      <p class="mt-1 text-sm text-stone-400">
        A3 情报调研 Agent · 联网采集公司业务、技术栈、动态与面试口碑（对应
        <code class="rounded bg-stone-100 px-1.5 py-0.5 text-xs">GET /api/intel?company=</code>
        接口）
      </p>
    </div>

    <!-- 搜索卡 -->
    <div class="card p-5">
      <div class="flex gap-2">
        <div class="relative flex-1">
          <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
          <input
            v-model="keyword"
            class="input-base pl-9"
            placeholder="输入公司名称"
            @keyup.enter="search()"
          />
        </div>
        <button class="btn-primary shrink-0" :disabled="searching || !keyword.trim()" @click="search()">
          <Loader2 v-if="searching" class="h-4 w-4 animate-spin" />
          <Search v-else class="h-4 w-4" />
          {{ searching ? '调研中' : '开始调研' }}
        </button>
      </div>
    </div>

    <!-- 调研动画：A3 四组维度依次执行 -->
    <div v-if="searching" class="card mt-5 animate-fade-in p-5">
      <p class="flex items-center gap-1.5 text-sm font-medium text-stone-700">
        <Globe class="h-4 w-4 text-brand-500" />
        正在为「{{ keyword }}」执行 4 组维度调研…
      </p>
      <div class="mt-4 space-y-3">
        <div v-for="(d, i) in INTEL_DIMENSIONS" :key="d.key" class="flex items-start gap-3">
          <span class="mt-0.5">
            <Loader2 v-if="stepStatus(i) === 'running'" class="h-4 w-4 animate-spin text-brand-500" />
            <span
              v-else-if="stepStatus(i) === 'done'"
              class="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500 text-white"
            >
              <Check class="h-2.5 w-2.5" />
            </span>
            <CircleDashed v-else class="h-4 w-4 text-stone-300" />
          </span>
          <div class="min-w-0">
            <p class="text-sm" :class="stepStatus(i) === 'pending' ? 'text-stone-400' : 'font-medium text-stone-800'">
              {{ d.label }}
            </p>
            <p class="mt-0.5 font-mono text-[11px] text-stone-400">
              查询词「{{ d.query.replace('{公司}', keyword) }}」 · 采集：{{ d.target }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- 调研失败提示 -->
    <div v-if="searchError && !searching" class="card mt-5 animate-fade-in border-red-100 p-4">
      <p class="text-sm text-red-500">{{ searchError }}</p>
    </div>

    <!-- 情报卡结果 -->
    <div v-if="card && !searching" class="card mt-5 animate-fade-up p-6">
      <div class="flex flex-wrap items-center gap-2">
        <h2 class="text-lg font-bold text-stone-900">{{ card.company }}</h2>
        <span
          class="badge"
          :class="
            fromCache
              ? 'border border-emerald-200 bg-emerald-50 text-emerald-700'
              : 'border border-brand-200 bg-brand-50 text-brand-700'
          "
        >
          <Database class="h-3 w-3" />
          {{ fromCache ? '缓存命中 · 未消耗搜索额度' : `本次联网调研 · ${provider || '搜索'} × 4 组查询` }}
        </span>
        <span v-if="card.offline" class="badge border border-amber-200 bg-amber-50 text-amber-600">未联网</span>
        <span class="ml-auto text-[11px] text-stone-300">检索于 {{ fmtDateTime(card.searched_at) }}</span>
      </div>

      <dl class="mt-5 space-y-4 text-sm">
        <div class="flex items-start gap-2.5">
          <Briefcase class="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
          <div>
            <dt class="text-xs text-stone-400">业务与产品</dt>
            <dd class="mt-0.5 leading-relaxed text-stone-700">{{ card.business }}</dd>
          </div>
        </div>
        <div class="flex items-start gap-2.5">
          <Cpu class="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
          <div>
            <dt class="text-xs text-stone-400">技术栈推测</dt>
            <dd class="mt-0.5 leading-relaxed text-stone-700">{{ card.tech_stack_guess }}</dd>
          </div>
        </div>
        <div class="flex items-start gap-2.5">
          <Newspaper class="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
          <div>
            <dt class="text-xs text-stone-400">近期动态</dt>
            <dd class="mt-0.5 leading-relaxed text-stone-700">{{ card.recent_news.join('；') }}</dd>
          </div>
        </div>
        <div class="flex items-start gap-2.5">
          <MessagesSquare class="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
          <div>
            <dt class="text-xs text-stone-400">面试口碑</dt>
            <dd class="mt-0.5 leading-relaxed text-stone-700">{{ card.interview_reputation }}</dd>
          </div>
        </div>
      </dl>

      <div class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-stone-100 pt-3">
        <span class="text-xs text-stone-400">来源</span>
        <template v-if="card.sources?.length">
          <a
            v-for="(s, i) in card.sources"
            :key="s"
            :href="s"
            target="_blank"
            rel="noopener"
            class="inline-flex items-center gap-1 text-xs text-brand-600 underline decoration-brand-300 underline-offset-2 hover:text-brand-700"
          >
            来源 {{ i + 1 }}
            <ExternalLink class="h-3 w-3" />
          </a>
        </template>
        <span v-else class="text-xs text-stone-300">（无来源：本次为占位情报卡）</span>
      </div>

      <div class="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-brand-50 p-4">
        <p class="text-xs leading-relaxed text-stone-600">
          情报会同步给出题官 Agent，用于定制「贴合这家公司」的追问与话题。
        </p>
        <router-link
          :to="`/setup?company=${encodeURIComponent(card.company)}`"
          class="btn-primary shrink-0 !px-4 !py-2 !text-xs"
        >
          基于该情报开始面试
          <ArrowRight class="h-3.5 w-3.5" />
        </router-link>
      </div>
    </div>

    <!-- 初始说明：调研维度与缓存策略 -->
    <div v-if="!card && !searching" class="card mt-5 p-6">
      <p class="text-sm font-semibold text-stone-800">A3 情报调研 · 固定 4 组查询维度</p>
      <div class="mt-3 overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead>
            <tr class="border-b border-stone-200 text-stone-400">
              <th class="py-2 pr-4 font-medium">查询组</th>
              <th class="py-2 pr-4 font-medium">查询词示例</th>
              <th class="py-2 font-medium">采集目标</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in INTEL_DIMENSIONS" :key="d.key" class="border-b border-stone-100 text-stone-600">
              <td class="py-2.5 pr-4 font-medium text-stone-700">{{ d.label }}</td>
              <td class="py-2.5 pr-4 font-mono text-[11px] text-stone-500">{公司} {{ d.query.replace('{公司} ', '') }}</td>
              <td class="py-2.5">{{ d.target }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="mt-4 text-[11px] leading-relaxed text-stone-400">
        缓存策略（两级，服务端）：公司情报 24 小时内复用（Redis 热缓存 → MySQL），命中缓存不消耗搜索额度；同一公司重复查询可看到「缓存命中」效果。
      </p>
    </div>
  </div>
</template>
