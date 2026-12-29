<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppHeader from './components/AppHeader.vue'

const route = useRoute()
// 面试间使用沉浸式内嵌顶栏，隐藏全局头部与底部
const bare = computed(() => route.meta.bare === true)
</script>

<template>
  <div class="flex min-h-screen flex-col bg-stone-50 text-stone-800">
    <AppHeader v-if="!bare" />
    <main class="flex flex-1 flex-col">
      <router-view />
    </main>
    <footer v-if="!bare" class="border-t border-stone-200 bg-white">
      <div
        class="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 text-xs text-stone-400"
      >
        <span>AI 模拟面试 · 10 个 Agent 协同的三轮全真模拟</span>
        <span>Vue3 + TailwindCSS</span>
      </div>
    </footer>
  </div>
</template>
