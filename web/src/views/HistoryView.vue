<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  Search,
  FileBarChart,
  PlayCircle,
  RotateCcw,
  Trash2,
  Building2,
  Briefcase,
  Inbox,
  CalendarDays,
} from 'lucide-vue-next'
import { useSessionStore } from '../stores/session.js'
import { CONCLUSION_STYLE, STAGE_META, fmtDate } from '../utils/format.js'

const router = useRouter()
const sessionStore = useSessionStore()

const keyword = ref('')
const deleting = ref(null) // 待确认删除的会话对象
const confirmDelete = ref(false)

onMounted(() => {
  sessionStore.ensureLoaded()
})

const list = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const arr = sessionStore.sortedSessions
  if (!kw) return arr
  return arr.filter(
    (s) => s.company.toLowerCase().includes(kw) || s.position.toLowerCase().includes(kw)
  )
})

const difficultyLabel = (s) => ({ easy: '轻松', normal: '标准', hard: '高压' }[s.difficulty] || '标准')

function doDelete() {
  if (!deleting.value) return
  sessionStore.deleteSession(deleting.value.id)
  deleting.value = null
  confirmDelete.value = false
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
    <div class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold text-stone-900">历史记录</h1>
        <p class="mt-1 text-sm text-stone-400">
          {{
            keyword.trim()
              ? `匹配 ${list.length} / ${sessionStore.sessions.length} 场`
              : `共 ${sessionStore.sessions.length} 场模拟面试`
          }}
        </p>
      </div>
      <div class="relative w-full sm:w-72">
        <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
        <input
          v-model="keyword"
          class="input-base pl-9"
          placeholder="按公司名或岗位搜索…"
        />
      </div>
    </div>

    <!-- 有记录 -->
    <div v-if="list.length" class="space-y-4">
      <div
        v-for="s in list"
        :key="s.id"
        class="card flex flex-col gap-4 p-5 transition-shadow hover:shadow-card-hover sm:flex-row sm:items-center"
      >
        <!-- 左：公司与岗位 -->
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="flex items-center gap-1.5 text-base font-semibold text-stone-900">
              <Building2 class="h-4 w-4 text-brand-500" />
              {{ s.company }}
            </h2>
            <span class="badge" :class="STAGE_META[s.stage]?.cls">{{ STAGE_META[s.stage]?.label || s.stage }}</span>
            <span class="badge bg-stone-100 text-stone-500">{{ difficultyLabel(s) }}</span>
          </div>
          <p class="mt-1 flex items-center gap-1.5 text-sm text-stone-500">
            <Briefcase class="h-3.5 w-3.5 text-stone-300" />
            {{ s.position }}
          </p>
          <p class="mt-1 flex items-center gap-1.5 text-xs text-stone-400">
            <CalendarDays class="h-3.5 w-3.5 text-stone-300" />
            {{ fmtDate(s.createdAt) }} ｜ 作答 {{ s.evaluationCount ?? 0 }} 题 ｜ {{ s.messageCount ?? 0 }} 条消息
          </p>
        </div>

        <!-- 中：得分与结论 -->
        <div class="flex items-center gap-4 sm:flex-col sm:items-end sm:gap-1">
          <template v-if="s.report">
            <p class="flex items-baseline gap-1">
              <span class="text-3xl font-bold tabular-nums text-stone-900">{{ s.report.overallScore }}</span>
              <span class="text-xs text-stone-400">/10</span>
            </p>
            <span class="badge" :class="CONCLUSION_STYLE[s.report.conclusion]">{{ s.report.conclusion }}</span>
          </template>
          <span v-else class="text-xs text-stone-300">未完成 · 暂无评分</span>
        </div>

        <!-- 右：操作 -->
        <div class="flex flex-wrap items-center gap-2 border-stone-100 sm:border-l sm:pl-4">
          <router-link
            v-if="s.report"
            :to="`/report/${s.id}`"
            class="btn-secondary !px-3 !py-1.5 !text-xs"
          >
            <FileBarChart class="h-3.5 w-3.5" />
            查看报告
          </router-link>
          <router-link :to="`/room/${s.id}`" class="btn-secondary !px-3 !py-1.5 !text-xs">
            <PlayCircle class="h-3.5 w-3.5" />
            {{ s.stage === 'interviewing' || s.stage === 'preparing' ? '继续面试' : '回放' }}
          </router-link>
          <router-link :to="`/setup?retry=${s.id}`" class="btn-secondary !px-3 !py-1.5 !text-xs">
            <RotateCcw class="h-3.5 w-3.5" />
            再来一次
          </router-link>
          <button
            class="btn-ghost !px-2.5 !py-1.5 !text-xs !text-red-400 hover:!bg-red-50 hover:!text-red-500"
            @click="deleting = s; confirmDelete = true"
          >
            <Trash2 class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>

    <!-- 空态 -->
    <div v-else class="card flex flex-col items-center px-6 py-16 text-center">
      <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-stone-100 text-stone-300">
        <Inbox class="h-7 w-7" />
      </span>
      <p class="mt-4 text-sm font-medium text-stone-600">
        {{ keyword ? '没有匹配的会话，换个关键词试试' : '还没有模拟面试记录' }}
      </p>
      <p class="mt-1 text-xs text-stone-400">
        {{ keyword ? '' : '输入三份材料，10 个 AI 面试官立刻为你开场' }}
      </p>
      <router-link v-if="!keyword" to="/setup" class="btn-primary mt-5">开始第一场模拟</router-link>
    </div>

    <!-- 删除确认 -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        leave-active-class="transition duration-150 ease-in"
        leave-to-class="opacity-0"
      >
        <div
          v-if="confirmDelete"
          class="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/35 p-4"
          @click.self="confirmDelete = false"
        >
          <div class="card w-full max-w-sm animate-pop p-6">
            <h3 class="text-base font-bold text-stone-900">删除这场面试？</h3>
            <p class="mt-2 text-sm leading-relaxed text-stone-500">
              将删除「{{ deleting?.company }} · {{ deleting?.position }}」的全部消息、评估与复盘报告，操作不可恢复。
            </p>
            <div class="mt-5 flex justify-end gap-2">
              <button class="btn-secondary" @click="confirmDelete = false">取消</button>
              <button
                class="inline-flex items-center gap-1.5 rounded-lg bg-red-500 px-5 py-2.5 text-sm font-medium text-white transition-all duration-150 hover:bg-red-600 active:scale-[0.98]"
                @click="doDelete"
              >
                <Trash2 class="h-4 w-4" />
                确认删除
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
