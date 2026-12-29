<script setup>
import { computed } from 'vue'

/**
 * 五维雷达图（SVG 手绘，零依赖）。
 * dims: [{ label, value }]，value 取值 0 ~ max（默认 10 分制）。
 */
const props = defineProps({
  dims: { type: Array, required: true },
  size: { type: Number, default: 250 },
  max: { type: Number, default: 10 },
})

const PAD = 34
const cx = computed(() => props.size / 2)
const cy = computed(() => props.size / 2)
const radius = computed(() => props.size / 2 - PAD)

const angleOf = (i, n) => -Math.PI / 2 + (2 * Math.PI * i) / n
const pt = (angle, r) => [cx.value + r * Math.cos(angle), cy.value + r * Math.sin(angle)]

const n = computed(() => props.dims.length)

const rings = computed(() =>
  [0.25, 0.5, 0.75, 1].map((ratio) => {
    const r = radius.value * ratio
    const pts = props.dims.map((_, i) => pt(angleOf(i, n.value), r).join(',')).join(' ')
    return { ratio, pts }
  })
)

const axes = computed(() =>
  props.dims.map((_, i) => {
    const [x, y] = pt(angleOf(i, n.value), radius.value)
    return { x1: cx.value, y1: cy.value, x2: x, y2: y }
  })
)

const dataPoints = computed(() =>
  props.dims.map((d, i) => {
    const ratio = Math.max(0.04, Math.min(1, d.value / props.max))
    return pt(angleOf(i, n.value), radius.value * ratio)
  })
)
const dataPolygon = computed(() => dataPoints.value.map((p) => p.join(',')).join(' '))

const labels = computed(() =>
  props.dims.map((d, i) => {
    const angle = angleOf(i, n.value)
    const [x, y] = pt(angle, radius.value + 18)
    const cos = Math.cos(angle)
    let anchor = 'middle'
    if (cos > 0.3) anchor = 'start'
    else if (cos < -0.3) anchor = 'end'
    return { x, y, anchor, label: d.label, value: d.value }
  })
)
</script>

<template>
  <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" class="mx-auto block">
    <!-- 网格环 -->
    <polygon
      v-for="ring in rings"
      :key="ring.ratio"
      :points="ring.pts"
      fill="none"
      stroke="#e7e5e4"
      stroke-width="1"
    />
    <!-- 轴线 -->
    <line
      v-for="(a, i) in axes"
      :key="'ax' + i"
      v-bind="a"
      stroke="#e7e5e4"
      stroke-width="1"
    />
    <!-- 数据区（纯色填充，非渐变） -->
    <polygon
      :points="dataPolygon"
      fill="#e8a33d"
      fill-opacity="0.22"
      stroke="#c9822a"
      stroke-width="2"
      stroke-linejoin="round"
    />
    <circle
      v-for="(p, i) in dataPoints"
      :key="'dp' + i"
      :cx="p[0]"
      :cy="p[1]"
      r="3"
      fill="#c9822a"
    />
    <!-- 维度标签与分值 -->
    <template v-for="(l, i) in labels" :key="'lb' + i">
      <text
        :x="l.x"
        :y="l.y"
        :text-anchor="l.anchor"
        class="fill-stone-500"
        style="font-size: 11px"
      >
        {{ l.label }}
      </text>
      <text
        :x="l.x"
        :y="l.y + 13"
        :text-anchor="l.anchor"
        class="fill-stone-800"
        style="font-size: 12px; font-weight: 600"
      >
        {{ l.value }}
      </text>
    </template>
  </svg>
</template>
