<script setup>
import { X } from 'lucide-vue-next'

/**
 * 通用弹层：Teleport + 居中卡片 + 遮罩，纯色无渐变，与全站弹窗样式一致。
 */
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: '' },
  size: { type: String, default: 'md' }, // md: max-w-md / lg: max-w-2xl
})

const emit = defineEmits(['close'])
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="opacity-0"
      leave-active-class="transition duration-150 ease-in"
      leave-to-class="opacity-0"
    >
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-stone-900/35 p-4"
        @click.self="emit('close')"
      >
        <div
          class="card animate-pop my-8 w-full p-6"
          :class="size === 'lg' ? 'max-w-2xl' : 'max-w-md'"
        >
          <div class="mb-4 flex items-center justify-between">
            <h3 class="text-base font-bold text-stone-900">{{ title }}</h3>
            <button class="btn-ghost !px-2" aria-label="关闭" @click="emit('close')">
              <X class="h-4 w-4" />
            </button>
          </div>
          <slot />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
