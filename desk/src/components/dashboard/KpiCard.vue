<template>
  <div
    class="rounded-xl border bg-gradient-to-br to-white p-5 shadow-sm"
    :class="t.card"
  >
    <div class="min-w-0 flex flex-col gap-2">
      <div class="text-xs font-medium uppercase tracking-wider text-ink-gray-6 truncate" :title="label">
        {{ label }}
      </div>
      <div class="text-3xl font-bold leading-none" :class="t.value">
        {{ display }}<span v-if="suffix && value != null" class="ml-0.5 text-xl font-bold">{{ suffix }}</span>
      </div>
      <div v-if="sub" class="text-sm text-ink-gray-6 truncate">{{ sub }}</div>
    </div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({
  label: String,
  value: [Number, String],
  sub: String,
  suffix: String,
  color: { type: String, default: 'gray' },
})

// Static class maps so Tailwind can detect every class at build time
const TONES = {
  gray: { card: 'from-gray-50 border-gray-100', value: 'text-gray-800' },
  blue: { card: 'from-blue-50 border-blue-100', value: 'text-blue-700' },
  green: { card: 'from-green-50 border-green-100', value: 'text-green-700' },
  red: { card: 'from-red-50 border-red-100', value: 'text-red-700' },
  amber: { card: 'from-amber-50 border-amber-100', value: 'text-amber-700' },
  orange: { card: 'from-orange-50 border-orange-100', value: 'text-orange-700' },
  violet: { card: 'from-violet-50 border-violet-100', value: 'text-violet-700' },
  purple: { card: 'from-purple-50 border-purple-100', value: 'text-purple-700' },
  teal: { card: 'from-teal-50 border-teal-100', value: 'text-teal-700' },
  cyan: { card: 'from-cyan-50 border-cyan-100', value: 'text-cyan-700' },
  pink: { card: 'from-pink-50 border-pink-100', value: 'text-pink-700' },
}
const t = computed(() => TONES[props.color] || TONES.gray)

const display = computed(() => {
  const v = props.value
  if (v == null) return '—'
  if (typeof v === 'number') return v.toLocaleString()
  return v
})
</script>
