<script setup>
import { computed } from 'vue'
import { Clapperboard, Loader2, Volume2 } from 'lucide-vue-next'
import { PERSONAS, ROUND_LABELS } from '../constants/data.js'
import { timeHM } from '../utils/format.js'
import { replay, playingId, loadingId } from '../composables/useSpeech.js'

const props = defineProps({
  message: { type: Object, required: true },
})

const persona = computed(() => PERSONAS[props.message.agent] || null)
const isCandidate = computed(() => props.message.role === 'candidate')
const isDirector = computed(() => props.message.role === 'director')
const isSystem = computed(() => props.message.role === 'system')
const msgKey = computed(() => String(props.message.id))
const isPlaying = computed(() => playingId.value === msgKey.value)
const isLoading = computed(() => loadingId.value === msgKey.value)

function onReplay() {
  replay(props.message, props.message.agent || 'hr')
}
</script>

<template>
  <!-- 系统 / 导演节奏语：居中灰色轻量展示 -->
  <div v-if="isSystem || isDirector" class="animate-fade-in my-3 flex justify-center">
    <span
      class="inline-flex max-w-xl items-center gap-1.5 rounded-full bg-stone-100 px-3 py-1 text-xs text-stone-500"
    >
      <Clapperboard v-if="isDirector" class="h-3 w-3 shrink-0 text-brand-500" />
      {{ message.content }}
    </span>
  </div>

  <!-- 候选人：右侧品牌色气泡 -->
  <div v-else-if="isCandidate" class="animate-fade-up my-3 flex justify-end">
    <div class="flex max-w-[78%] flex-col items-end gap-1">
      <div
        class="rounded-2xl rounded-tr-sm bg-brand-500 px-4 py-2.5 text-sm leading-relaxed text-white"
      >
        <span class="whitespace-pre-line">{{ message.content }}</span>
      </div>
      <span class="px-1 text-[11px] text-stone-400">
        {{ timeHM(message.createdAt) }}
      </span>
    </div>
  </div>

  <!-- 面试官：左侧头像 + 姓名 + 轮次 + 语音重播 -->
  <div v-else class="animate-fade-up my-3 flex gap-2.5">
    <img
      :src="persona?.avatar"
      :alt="persona?.name"
      class="h-9 w-9 shrink-0 rounded-full border border-stone-200 bg-brand-50 object-cover"
    />
    <div class="flex max-w-[80%] flex-col items-start gap-1">
      <span class="flex items-center gap-2 px-1 text-[11px] text-stone-400">
        <span class="font-medium text-stone-600">{{ persona?.name || '面试官' }}</span>
        <span class="rounded bg-stone-100 px-1.5 py-0.5">{{ ROUND_LABELS[message.round] || '' }}</span>
        {{ timeHM(message.createdAt) }}
        <button
          class="-ml-0.5 flex h-5 w-5 items-center justify-center rounded-full transition-colors"
          :class="isPlaying ? 'text-brand-600' : 'text-stone-300 hover:text-brand-500'"
          :title="isPlaying ? '停止朗读' : '朗读本条'"
          :aria-label="'朗读本条'"
          @click="onReplay"
        >
          <Loader2 v-if="isLoading" class="h-3.5 w-3.5 animate-spin" />
          <Volume2
            v-else
            class="h-3.5 w-3.5"
            :class="isPlaying ? 'animate-pulse' : ''"
          />
        </button>
      </span>
      <div
        class="rounded-2xl rounded-tl-sm border border-stone-200 bg-white px-4 py-2.5 text-sm leading-relaxed"
        :class="isPlaying ? 'border-brand-300' : 'text-stone-800'"
      >
        <span class="whitespace-pre-line">{{ message.content }}</span>
      </div>
    </div>
  </div>
</template>
