<script setup>
import { Bot, House, PlusCircle, Globe, Users, History } from 'lucide-vue-next'
import UserMenu from './UserMenu.vue'

const navs = [
  { to: '/', label: '首页', icon: House, exact: true },
  { to: '/setup', label: '开始面试', icon: PlusCircle, exact: false },
  { to: '/intel', label: '公司情报', icon: Globe, exact: false },
  { to: '/agents', label: 'Agent 团队', icon: Users, exact: false },
  { to: '/history', label: '历史记录', icon: History, exact: false },
]
</script>

<template>
  <header class="sticky top-0 z-40 border-b border-stone-200 bg-white/95 backdrop-blur">
    <div class="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4">
      <!-- Logo -->
      <router-link to="/" class="flex shrink-0 items-center gap-2.5">
        <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500 text-white">
          <Bot class="h-5 w-5" />
        </span>
        <span class="hidden flex-col leading-tight sm:flex">
          <span class="text-base font-bold text-stone-900">AI 模拟面试</span>
          <span class="text-[11px] text-stone-400">多 Agent 全真模拟</span>
        </span>
      </router-link>

      <!-- 顶部菜单：小屏仅图标，sm 起显示文字 -->
      <nav class="flex items-center gap-0.5 sm:gap-1">
        <router-link
          v-for="item in navs"
          :key="item.label"
          :to="item.to"
          custom
          v-slot="{ href, navigate, isActive, isExactActive }"
        >
          <a
            :href="href"
            :title="item.label"
            :aria-label="item.label"
            class="flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors duration-150 sm:px-3"
            :class="
              (item.exact ? isExactActive : isActive)
                ? 'bg-brand-50 text-brand-700'
                : 'text-stone-500 hover:bg-stone-100 hover:text-stone-800'
            "
            @click="navigate"
          >
            <component :is="item.icon" class="h-4 w-4 shrink-0" />
            <span class="hidden sm:inline">{{ item.label }}</span>
          </a>
        </router-link>
      </nav>

      <!-- 用户下拉菜单（不放通知铃铛） -->
      <UserMenu />
    </div>
  </header>
</template>
