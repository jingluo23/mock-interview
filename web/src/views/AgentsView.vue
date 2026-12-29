<script setup>
import {
  ArrowRight,
  FileSearch,
  Target,
  Globe,
  ListChecks,
  Clapperboard,
  UserRound,
  Code2,
  Building2,
  Gauge,
  GraduationCap,
  FileText,
  MessagesSquare,
  FileBarChart,
} from 'lucide-vue-next'
import { AGENT_GROUPS } from '../constants/data.js'

/**
 * Agent 团队页：十大 Agent 按三链路分组展示（对应设计书第 4 章多 Agent 协同设计）。
 * 首页角色墙是概览入口，本页补全每个角色的代号、职责与输入 / 输出契约。
 */
const ICONS = {
  FileSearch,
  Target,
  Globe,
  ListChecks,
  Clapperboard,
  UserRound,
  Code2,
  Building2,
  Gauge,
  GraduationCap,
}

const PIPELINE = [
  { icon: FileText, title: '三份材料', desc: '公司名称 + 个人简历 + 目标岗位 JD' },
  { icon: FileSearch, title: '会前准备链', desc: '考点地图 + 情报卡 + 分轮题库' },
  { icon: MessagesSquare, title: '面试执行链', desc: '导演调度三轮对话 + 实时评分' },
  { icon: FileBarChart, title: '会后复盘链', desc: '总评报告 + 30 天改进计划' },
]
</script>

<template>
  <div class="mx-auto w-full max-w-6xl flex-1 px-4 py-10">
    <!-- 页头 -->
    <div class="mb-8">
      <h1 class="text-2xl font-bold text-stone-900">Agent 团队</h1>
      <p class="mt-1 text-sm text-stone-400">
        10 个分工明确的 AI 面试官 · 3 条链路协同——会前调研、会中追问、会后复盘，各司其职
      </p>
    </div>

    <!-- 协作流程概览 -->
    <div class="card grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
      <div v-for="(p, i) in PIPELINE" :key="p.title" class="flex items-start gap-3">
        <span
          class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-sm font-bold"
          :class="i === 0 ? 'bg-stone-100 text-stone-500' : 'bg-brand-50 text-brand-600'"
        >
          <component :is="p.icon" class="h-[18px] w-[18px]" />
        </span>
        <div class="min-w-0">
          <p class="text-sm font-semibold text-stone-800">{{ p.title }}</p>
          <p class="mt-0.5 text-xs leading-relaxed text-stone-400">{{ p.desc }}</p>
        </div>
      </div>
    </div>

    <!-- 三链路分组 -->
    <section v-for="g in AGENT_GROUPS" :key="g.key" class="mt-10">
      <div class="flex flex-wrap items-center gap-2.5">
        <h2 class="text-lg font-bold text-stone-900">{{ g.label }}</h2>
        <span class="badge border border-brand-200 bg-brand-50 text-brand-700">{{ g.count }}</span>
      </div>
      <p class="mt-1 text-sm text-stone-400">{{ g.desc }}</p>

      <div
        class="mt-4 grid gap-4 sm:grid-cols-2"
        :class="g.key === 'mid' && 'lg:grid-cols-3'"
      >
        <div
          v-for="a in g.agents"
          :key="a.code"
          class="card group p-5 transition-all duration-200 hover:-translate-y-1 hover:border-brand-300 hover:shadow-card-hover"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="flex items-center gap-2.5">
              <span
                class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600"
              >
                <component :is="ICONS[a.icon]" class="h-5 w-5" />
              </span>
              <div class="min-w-0">
                <p class="text-sm font-semibold text-stone-800">{{ a.name }}</p>
                <code class="text-[10px] text-stone-400">{{ a.code }}</code>
              </div>
            </div>
            <span class="badge shrink-0 bg-stone-100 text-stone-500">{{ a.stage }}</span>
          </div>

          <p class="mt-3 text-sm leading-relaxed text-stone-600">{{ a.duty }}</p>

          <dl class="mt-4 space-y-1.5 border-t border-stone-100 pt-3 text-xs">
            <div class="flex gap-2">
              <dt class="shrink-0 font-medium text-brand-600">输入</dt>
              <dd class="leading-relaxed text-stone-500">{{ a.io.input }}</dd>
            </div>
            <div class="flex gap-2">
              <dt class="shrink-0 font-medium text-brand-600">输出</dt>
              <dd class="leading-relaxed text-stone-500">{{ a.io.output }}</dd>
            </div>
          </dl>
        </div>
      </div>
    </section>

    <!-- 底部 CTA -->
    <div class="card mt-10 flex flex-col items-center bg-brand-50 p-8 text-center">
      <h2 class="text-xl font-bold text-stone-900">召唤这支团队，只需三份材料</h2>
      <p class="mt-2 max-w-md text-sm text-stone-500">
        输入公司 + 简历 + JD，10 个 Agent 即刻开工：会前 4 个调研出题，会中 5 个拟真追问，会后 1 个交付复盘报告。
      </p>
      <router-link to="/setup" class="btn-primary mt-6 px-8 py-3 text-base">
        开始模拟面试
        <ArrowRight class="h-4 w-4" />
      </router-link>
    </div>
  </div>
</template>
