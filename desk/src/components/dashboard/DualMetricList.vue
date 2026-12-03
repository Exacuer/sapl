<template>
  <component :is="bare ? 'div' : CardFrame" v-bind="bare ? {} : { title }">
    <div v-if="!items?.length" class="text-sm text-ink-gray-5">No data</div>
    <div v-else class="flex flex-col gap-3">
      <div v-for="item in items" :key="item.name" class="flex flex-col gap-1">
        <div class="flex justify-between text-sm">
          <span class="text-ink-gray-7">{{ item.name }}</span>
          <span class="text-ink-gray-6">
            <span class="text-ink-green-3 font-medium">+{{ item.joiners || 0 }}</span>
            /
            <span class="text-ink-red-3 font-medium">-{{ item.leavers || 0 }}</span>
          </span>
        </div>
        <div class="flex gap-1 h-2">
          <div class="rounded-full bg-green-500" :style="{ width: pct(item.joiners) + '%' }" />
          <div class="rounded-full bg-red-400" :style="{ width: pct(item.leavers) + '%' }" />
        </div>
      </div>
    </div>
  </component>
</template>
<script setup>
import CardFrame from '@/components/dashboard/CardFrame.vue'
import { computed } from 'vue'
const props = defineProps({
  title: String,
  items: { type: Array, default: () => [] },
  // Render without the card frame, e.g. inside ChartPanel
  bare: { type: Boolean, default: false },
})
const max = computed(() =>
  Math.max(1, ...props.items.flatMap((i) => [Number(i.joiners) || 0, Number(i.leavers) || 0]))
)
function pct(v) {
  return Math.round(((Number(v) || 0) / max.value) * 100)
}
</script>
