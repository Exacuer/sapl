<template>
  <component
    :is="bare ? 'div' : CardFrame"
    v-bind="bare ? { class: 'flex h-full flex-col' } : { title }"
  >
    <div v-if="!items?.length" class="flex min-h-[88px] flex-1 items-center text-sm text-ink-gray-5">
      No data
    </div>
    <div v-else class="flex flex-col gap-2">
      <div v-for="item in items" :key="item.name" class="flex flex-col gap-1">
        <div class="flex justify-between text-sm">
          <span class="text-ink-gray-7 truncate pr-2">{{ item.name }}</span>
          <span class="font-medium text-ink-gray-9">{{ item.value }}</span>
        </div>
        <div class="h-2 rounded-full bg-surface-gray-2 overflow-hidden">
          <div
            class="h-full rounded-full"
            :style="{ width: pct(item.value) + '%', background: item.color || '#6366f1' }"
          />
        </div>
      </div>
    </div>
  </component>
</template>
<script setup>
import { computed } from 'vue'
import CardFrame from '@/components/dashboard/CardFrame.vue'
const props = defineProps({
  title: String,
  items: { type: Array, default: () => [] },
  // Render only the bars (no border / title), e.g. inside ChartPanel
  bare: { type: Boolean, default: false },
})
const max = computed(() => Math.max(1, ...props.items.map((i) => Number(i.value) || 0)))
function pct(v) {
  return Math.round(((Number(v) || 0) / max.value) * 100)
}
</script>
