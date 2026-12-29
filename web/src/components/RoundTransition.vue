<script setup>
import { ROUND_LABELS } from '../constants/data.js'

/**
 * 轮次切换全屏过场：展示下一轮面试官人设卡片（约 2.6s 自动消失）。
 * data: { round, roundType, interviewer, closing, persona }，为 null 时不渲染。
 */
defineProps({
  data: { type: Object, default: null },
})
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition duration-300 ease-out"
      enter-from-class="opacity-0"
      leave-active-class="transition duration-300 ease-in"
      leave-to-class="opacity-0"
    >
      <div
        v-if="data"
        class="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/35 px-4"
      >
        <div class="card animate-pop w-full max-w-sm p-8 text-center">
          <p class="text-xs font-medium tracking-widest text-brand-600">
            第 {{ data.round + 1 }} 轮 · {{ ROUND_LABELS[data.round] }}
          </p>
          <img
            :src="data.persona.avatar"
            :alt="data.persona.name"
            class="mx-auto my-4 h-24 w-24 rounded-full border-2 border-brand-200 bg-brand-50 object-cover"
          />
          <h3 class="text-lg font-bold text-stone-900">{{ data.persona.name }}</h3>
          <p class="mt-0.5 text-sm text-stone-500">{{ data.persona.title }}</p>
          <p class="mt-3 text-sm leading-relaxed text-stone-600">{{ data.persona.persona }}</p>
          <p v-if="data.closing" class="mt-4 border-t border-stone-100 pt-3 text-xs text-stone-400">
            上一轮面试官：{{ data.closing }}
          </p>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
