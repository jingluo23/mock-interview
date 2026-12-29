<script setup>
import { FileSearch, MessagesSquare, FileBarChart, Keyboard, LogOut, RefreshCcw, RotateCcw, Clapperboard } from 'lucide-vue-next'
import BaseModal from './BaseModal.vue'

defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close'])

const FLOW = [
  { icon: FileSearch, title: '第 1 步 · 输入三份材料', desc: '公司名称 + 目标岗位 JD + 个人简历（各至少 200 字），选择面试难度（追问上限 1/2/3 次）。' },
  { icon: MessagesSquare, title: '第 2 步 · 三轮拟真对话', desc: '会前 4 个 Agent 完成调研与出题后，依次进入 HR 初面 → 技术面 → 总监终面，导演 Agent 实时决定追问、换题与换轮。' },
  { icon: FileBarChart, title: '第 3 步 · 查看复盘报告', desc: '五维雷达、逐题回顾（每条评分引用你的回答原文）、优势短板与 30 天改进计划，支持导出 Markdown。' },
]

const TIPS = [
  { icon: Keyboard, text: 'Enter 发送回答，Shift + Enter 换行；中文输入法选词的 Enter 不会误发送' },
  { icon: Clapperboard, text: '换轮时会出现全屏过场卡片，介绍下一位面试官的人设' },
  { icon: LogOut, text: '随时可点「提前结束」，基于已答题目生成复盘报告' },
  { icon: RefreshCcw, text: '中途刷新或关闭页面不丢进度，回到历史记录可继续面试' },
  { icon: RotateCcw, text: '历史记录里可「再来一次」，复用同套材料重新开一场' },
]
</script>

<template>
  <BaseModal :open="open" title="使用指南" size="lg" @close="emit('close')">
    <div class="space-y-3">
      <div v-for="f in FLOW" :key="f.title" class="flex items-start gap-3 rounded-xl bg-stone-50 p-3.5">
        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white text-brand-600">
          <component :is="f.icon" class="h-[18px] w-[18px]" />
        </span>
        <div>
          <p class="text-sm font-semibold text-stone-800">{{ f.title }}</p>
          <p class="mt-1 text-xs leading-relaxed text-stone-500">{{ f.desc }}</p>
        </div>
      </div>
    </div>

    <p class="mb-2 mt-5 text-xs font-medium text-stone-400">面试间操作要点</p>
    <ul class="space-y-2">
      <li v-for="t in TIPS" :key="t.text" class="flex items-start gap-2 text-xs leading-relaxed text-stone-600">
        <component :is="t.icon" class="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-500" />
        {{ t.text }}
      </li>
    </ul>

    <p class="mt-4 border-t border-stone-100 pt-3 text-[11px] leading-relaxed text-stone-400">
      面试官话语、实时评分与复盘报告均由后端 AI Agent 生成，公司情报由联网调研实时采集。
    </p>
  </BaseModal>
</template>
