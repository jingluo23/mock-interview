<script setup>
import { computed } from 'vue'
import { Bot } from 'lucide-vue-next'
import BaseModal from './BaseModal.vue'
import { AGENT_WALL } from '../constants/data.js'

defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close'])

const groups = computed(() => {
  const pre = AGENT_WALL.filter((a) => a.stage.includes('会前'))
  const mid = AGENT_WALL.filter((a) => a.stage.includes('会中'))
  const post = AGENT_WALL.filter((a) => a.stage === '会后')
  return [
    { label: '会前准备链 · 4 个', desc: '简历深挖 → 岗位画像 → 情报调研 → 出题官', agents: pre },
    { label: '面试执行链 · 5 个', desc: '评估官 + 面试导演（Supervisor）调度 HR / 技术 / 总监三位面试官', agents: mid },
    { label: '会后复盘链 · 1 个', desc: '复盘教练：总评报告与 30 天改进计划', agents: post },
  ]
})

const FRONTEND_STACK = ['Vue 3', 'Vite', 'TailwindCSS', 'Pinia', 'Vue Router']
const BACKEND_STACK = ['FastAPI', 'LangGraph', 'DeepSeek', 'faster-whisper', 'Tavily', 'MySQL 8', 'Redis 7']
</script>

<template>
  <BaseModal :open="open" title="关于系统" size="lg" @close="emit('close')">
    <div class="flex items-start gap-3 rounded-xl bg-brand-50 p-4">
      <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-500 text-white">
        <Bot class="h-5 w-5" />
      </span>
      <p class="text-sm leading-relaxed text-stone-600">
        <span class="font-semibold text-stone-800">[多Agent+LangGraph] AI 模拟面试系统</span>
        ——输入公司 + 简历 + JD 三份材料，一支会调研、会出题、会追问、会评分、会复盘的 AI 面试官团队，
        为求职者提供「会前情报 → 三轮拟真 → 会后复盘」的全流程面试演练。
      </p>
    </div>

    <p class="mb-2 mt-5 text-xs font-medium text-stone-400">十大 Agent 协同</p>
    <div class="space-y-2.5">
      <div v-for="g in groups" :key="g.label" class="rounded-xl border border-stone-200 p-3.5">
        <p class="text-sm font-semibold text-stone-800">{{ g.label }}</p>
        <p class="mt-0.5 text-[11px] text-stone-400">{{ g.desc }}</p>
        <div class="mt-2 flex flex-wrap gap-1.5">
          <span
            v-for="a in g.agents"
            :key="a.code"
            class="badge bg-stone-100 text-stone-600"
            :title="a.duty"
            >{{ a.name }}</span
          >
        </div>
      </div>
    </div>

    <div class="mt-5 grid gap-4 sm:grid-cols-2">
      <div>
        <p class="mb-2 text-xs font-medium text-stone-400">当前前端</p>
        <div class="flex flex-wrap gap-1.5">
          <span v-for="t in FRONTEND_STACK" :key="t" class="badge border border-brand-200 bg-brand-50 text-brand-700">{{ t }}</span>
        </div>
      </div>
      <div>
        <p class="mb-2 text-xs font-medium text-stone-400">后端规划（设计书 v1.0）</p>
        <div class="flex flex-wrap gap-1.5">
          <span v-for="t in BACKEND_STACK" :key="t" class="badge bg-stone-100 text-stone-600">{{ t }}</span>
        </div>
      </div>
    </div>

    <p class="mt-4 border-t border-stone-100 pt-3 text-[11px] text-stone-400">
      v1.0 · 前后端全链路对接 · 10 个 Agent 协同驱动
    </p>
  </BaseModal>
</template>
