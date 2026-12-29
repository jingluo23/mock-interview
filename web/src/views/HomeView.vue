<script setup>
import {
  ArrowRight,
  History,
  Search,
  MessagesSquare,
  FileBarChart,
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
  Sparkles,
} from 'lucide-vue-next'
import { AGENT_WALL } from '../constants/data.js'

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

const FLOW = [
  {
    icon: Search,
    title: '会前调研',
    desc: '简历深挖 + 岗位画像 + 联网情报，4 个 Agent 把三份材料变成考点地图与分轮题库。',
  },
  {
    icon: MessagesSquare,
    title: '三轮对话',
    desc: 'HR 初面 → 技术面 → 总监终面，导演 Agent 实时决定追问、换题与换轮。',
  },
  {
    icon: FileBarChart,
    title: '复盘报告',
    desc: '五维雷达 + 逐题回顾 + 优势短板 + 30 天改进计划，每条评分都引用你的回答原文。',
  },
]
</script>

<template>
  <div>
    <!-- ================= Hero ================= -->
    <section class="border-b border-stone-200 bg-white">
      <div class="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 lg:grid-cols-2 lg:py-20">
        <div class="animate-fade-up">
          <span class="badge border border-brand-200 bg-brand-50 text-brand-700">
            <Sparkles class="h-3.5 w-3.5" />
            多 Agent + LangGraph 架构 · 前端演示版
          </span>
          <h1 class="mt-5 text-4xl font-bold leading-tight tracking-tight text-stone-900 sm:text-5xl">
            三步拟真面试<br />
            <span class="text-brand-600">调研 → 对话 → 复盘</span>
          </h1>
          <p class="mt-5 max-w-lg text-base leading-relaxed text-stone-500">
            输入公司名称 + 个人简历 + 目标岗位 JD，10 个分工明确的 AI 面试官为你定制一场
            全真模拟：会前情报、三轮追问、实时评分、逐题复盘，一站完成。
          </p>
          <div class="mt-8 flex flex-wrap gap-3">
            <router-link to="/setup" class="btn-primary px-6 py-3 text-base">
              开始模拟面试
              <ArrowRight class="h-4 w-4" />
            </router-link>
            <router-link to="/history" class="btn-secondary px-6 py-3 text-base">
              <History class="h-4 w-4" />
              历史记录
            </router-link>
          </div>
          <dl class="mt-10 flex gap-8">
            <div>
              <dt class="text-2xl font-bold text-stone-900">10 个</dt>
              <dd class="mt-0.5 text-xs text-stone-400">AI 面试官协同</dd>
            </div>
            <div>
              <dt class="text-2xl font-bold text-stone-900">3 轮</dt>
              <dd class="mt-0.5 text-xs text-stone-400">HR / 技术 / 总监拟真</dd>
            </div>
            <div>
              <dt class="text-2xl font-bold text-stone-900">5 维</dt>
              <dd class="mt-0.5 text-xs text-stone-400">雷达评分与改进计划</dd>
            </div>
          </dl>
        </div>
        <div class="animate-fade-in relative">
          <img
            src="/images/hero-interview.png"
            alt="AI 模拟面试场景插画"
            class="w-full rounded-2xl border border-stone-200 shadow-card"
          />
        </div>
      </div>
    </section>

    <!-- ================= 三步流程 ================= -->
    <section id="flow" class="mx-auto max-w-6xl scroll-mt-20 px-4 py-14">
      <h2 class="text-center text-2xl font-bold text-stone-900">一场全真模拟，是这样跑起来的</h2>
      <p class="mt-2 text-center text-sm text-stone-400">输入三份材料 → 会前情报 → 三轮拟真面试 → 会后复盘报告</p>
      <div class="mt-10 grid gap-5 md:grid-cols-3">
        <div
          v-for="(f, i) in FLOW"
          :key="f.title"
          class="card group p-6 transition-all duration-200 hover:-translate-y-1 hover:shadow-card-hover"
        >
          <div class="flex items-center justify-between">
            <span class="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
              <component :is="f.icon" class="h-5 w-5" />
            </span>
            <span class="text-3xl font-bold text-stone-100 transition-colors group-hover:text-brand-100">
              0{{ i + 1 }}
            </span>
          </div>
          <h3 class="mt-4 text-lg font-semibold text-stone-900">{{ f.title }}</h3>
          <p class="mt-2 text-sm leading-relaxed text-stone-500">{{ f.desc }}</p>
        </div>
      </div>
    </section>

    <!-- ================= 十大 Agent 角色墙 ================= -->
    <section id="agents" class="scroll-mt-20 border-y border-stone-200 bg-white">
      <div class="mx-auto max-w-6xl px-4 py-14">
        <h2 class="text-center text-2xl font-bold text-stone-900">十大 Agent 角色墙</h2>
        <p class="mt-2 flex flex-wrap items-center justify-center gap-1.5 text-center text-sm text-stone-400">
          会前 4 个 · 会中 5 个 · 会后 1 个，各司其职（悬停查看职责）
          <router-link
            to="/agents"
            class="inline-flex items-center gap-0.5 font-medium text-brand-600 hover:text-brand-700 hover:underline"
          >
            查看完整团队分工
            <ArrowRight class="h-3.5 w-3.5" />
          </router-link>
        </p>
        <div class="mt-10 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          <div
            v-for="a in AGENT_WALL"
            :key="a.code"
            class="card group p-4 transition-all duration-200 hover:-translate-y-1 hover:border-brand-300 hover:shadow-card-hover"
            :title="a.duty"
          >
            <div class="flex items-center gap-2.5">
              <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                <component :is="ICONS[a.icon]" class="h-[18px] w-[18px]" />
              </span>
              <div class="min-w-0">
                <p class="truncate text-sm font-semibold text-stone-800">{{ a.name }}</p>
                <p class="text-[10px] text-stone-400">{{ a.stage }}</p>
              </div>
            </div>
            <p
              class="mt-3 text-[11px] leading-relaxed text-stone-500 opacity-80 transition-opacity duration-200 group-hover:opacity-100 lg:opacity-0"
            >
              {{ a.duty }}
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- ================= 底部 CTA ================= -->
    <section class="mx-auto max-w-6xl px-4 py-14">
      <div class="card flex flex-col items-center bg-brand-50 p-10 text-center">
        <h2 class="text-2xl font-bold text-stone-900">准备好迎接你的下一场面试了吗？</h2>
        <p class="mt-2 max-w-md text-sm text-stone-500">
          只需三份材料，AI 面试官团队即刻开工。练完即刻拿到带评分依据的复盘报告。
        </p>
        <router-link to="/setup" class="btn-primary mt-6 px-8 py-3 text-base">
          免费开始模拟
          <ArrowRight class="h-4 w-4" />
        </router-link>
      </div>
    </section>
  </div>
</template>
