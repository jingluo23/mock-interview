<script setup>
import { computed } from 'vue'
import { CalendarDays } from 'lucide-vue-next'
import { useSessionStore } from '../stores/session.js'
import BaseModal from './BaseModal.vue'
import { CONCLUSION_STYLE, fmtDate } from '../utils/format.js'

defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close'])

const ss = useSessionStore()
ss.ensureLoaded()

const stats = computed(() => {
  const all = ss.sortedSessions
  const done = all.filter((s) => s.report)
  const scores = done.map((s) => s.report.overallScore)
  const badges = {}
  done.forEach((s) => {
    badges[s.report.conclusion] = (badges[s.report.conclusion] || 0) + 1
  })
  return {
    total: all.length,
    done: done.length,
    ongoing: all.length - done.length,
    avg: scores.length
      ? Math.round((scores.reduce((a, b) => a + b, 0) / scores.length) * 10) / 10
      : null,
    best: scores.length ? Math.max(...scores) : null,
    badges,
    lastDate: all[0]?.createdAt,
  }
})
</script>

<template>
  <BaseModal :open="open" title="个人概览" @close="emit('close')">
    <template v-if="stats.total">
      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-xl bg-stone-50 p-3.5">
          <p class="text-xs text-stone-400">总场次</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-stone-900">{{ stats.total }}</p>
        </div>
        <div class="rounded-xl bg-stone-50 p-3.5">
          <p class="text-xs text-stone-400">已完成 / 进行中</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-stone-900">
            {{ stats.done }} <span class="text-base font-normal text-stone-300">/</span> {{ stats.ongoing }}
          </p>
        </div>
        <div class="rounded-xl bg-stone-50 p-3.5">
          <p class="text-xs text-stone-400">平均总分</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-brand-600">
            {{ stats.avg ?? '—' }}<span v-if="stats.avg !== null" class="text-sm font-normal text-stone-300"> /10</span>
          </p>
        </div>
        <div class="rounded-xl bg-stone-50 p-3.5">
          <p class="text-xs text-stone-400">最佳成绩</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-emerald-600">
            {{ stats.best ?? '—' }}<span v-if="stats.best !== null" class="text-sm font-normal text-stone-300"> /10</span>
          </p>
        </div>
      </div>

      <div v-if="Object.keys(stats.badges).length" class="mt-4">
        <p class="mb-2 text-xs font-medium text-stone-400">结论分布</p>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="(count, label) in stats.badges"
            :key="label"
            class="badge px-3 py-1"
            :class="CONCLUSION_STYLE[label] || 'bg-stone-100 text-stone-600'"
          >
            {{ label }} × {{ count }}
          </span>
        </div>
      </div>

      <p
        v-if="stats.lastDate"
        class="mt-4 flex items-center gap-1.5 border-t border-stone-100 pt-3 text-xs text-stone-400"
      >
        <CalendarDays class="h-3.5 w-3.5" />
        最近一次练习：{{ fmtDate(stats.lastDate) }}
      </p>
    </template>

    <template v-else>
      <p class="py-4 text-center text-sm text-stone-500">还没有模拟面试记录</p>
      <div class="flex justify-center">
        <router-link to="/setup" class="btn-primary" @click="emit('close')">开始第一场模拟</router-link>
      </div>
    </template>
  </BaseModal>
</template>
