<script setup>
import { computed } from 'vue'
import { Check } from 'lucide-vue-next'
import { ROUND_LABELS } from '../constants/data.js'

const props = defineProps({
  current: { type: Number, default: 0 },
  finished: { type: Boolean, default: false },
})

const steps = computed(() =>
  ROUND_LABELS.map((label, i) => ({
    label,
    state: props.finished || i < props.current ? 'done' : i === props.current ? 'active' : 'pending',
  }))
)
</script>

<template>
  <div class="flex items-center gap-1.5">
    <template v-for="(s, i) in steps" :key="s.label">
      <div class="flex items-center gap-1.5">
        <span
          class="flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-semibold transition-colors"
          :class="
            s.state === 'done'
              ? 'bg-brand-600 text-white'
              : s.state === 'active'
                ? 'bg-brand-100 text-brand-700 ring-2 ring-brand-500'
                : 'bg-stone-100 text-stone-400'
          "
        >
          <Check v-if="s.state === 'done'" class="h-3 w-3" />
          <template v-else>{{ i + 1 }}</template>
        </span>
        <span
          class="hidden text-xs font-medium sm:block"
          :class="s.state === 'pending' ? 'text-stone-400' : 'text-stone-700'"
          >{{ s.label }}</span
        >
      </div>
      <span
        v-if="i < steps.length - 1"
        class="h-px w-4 sm:w-6"
        :class="i < current || finished ? 'bg-brand-400' : 'bg-stone-200'"
      />
    </template>
  </div>
</template>
