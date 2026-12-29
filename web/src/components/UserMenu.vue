<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { ChevronDown, Gauge, BookOpen, Info } from 'lucide-vue-next'
import UserStatsModal from './UserStatsModal.vue'
import GuideModal from './GuideModal.vue'
import AboutModal from './AboutModal.vue'

const open = ref(false)
const statsOpen = ref(false)
const guideOpen = ref(false)
const aboutOpen = ref(false)

function onDocClick() {
  open.value = false
}
onMounted(() => document.addEventListener('click', onDocClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))

const items = [
  { label: '个人概览', icon: Gauge, act: () => (statsOpen.value = true) },
  { label: '使用指南', icon: BookOpen, act: () => (guideOpen.value = true) },
  { label: '关于系统', icon: Info, act: () => (aboutOpen.value = true) },
]

function pick(item) {
  open.value = false
  item.act()
}
</script>

<template>
  <div class="relative shrink-0" @click.stop>
    <button
      class="flex items-center gap-1.5 rounded-lg py-1 pl-1 pr-2 transition-colors duration-150 hover:bg-stone-100"
      :class="open ? 'bg-stone-100' : ''"
      :aria-label="'用户菜单'"
      @click="open = !open"
    >
      <span
        class="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-sm font-semibold text-brand-700"
        >面</span
      >
      <span class="hidden text-sm text-stone-600 md:block">求职者</span>
      <ChevronDown
        class="h-3.5 w-3.5 text-stone-400 transition-transform duration-150"
        :class="open ? 'rotate-180' : ''"
      />
    </button>

    <Transition
      enter-active-class="transition duration-150 ease-out"
      enter-from-class="opacity-0 -translate-y-1"
      leave-active-class="transition duration-100 ease-in"
      leave-to-class="opacity-0 -translate-y-1"
    >
      <div v-if="open" class="card absolute right-0 top-full z-50 mt-2 w-44 p-1.5">
        <button
          v-for="item in items"
          :key="item.label"
          class="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-stone-600 transition-colors duration-150 hover:bg-brand-50 hover:text-brand-700"
          @click="pick(item)"
        >
          <component :is="item.icon" class="h-4 w-4 text-stone-400" />
          {{ item.label }}
        </button>
        <p class="border-t border-stone-100 px-3 pb-1 pt-2 text-[10px] text-stone-300">
          AI 模拟面试 · v1.0
        </p>
      </div>
    </Transition>

    <UserStatsModal :open="statsOpen" @close="statsOpen = false" />
    <GuideModal :open="guideOpen" @close="guideOpen = false" />
    <AboutModal :open="aboutOpen" @close="aboutOpen = false" />
  </div>
</template>
