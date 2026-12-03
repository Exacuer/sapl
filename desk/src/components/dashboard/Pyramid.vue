<template>
  <component :is="bare ? 'div' : CardFrame" v-bind="bare ? {} : { title }">
    <div v-if="!items?.length" class="text-sm text-ink-gray-5">No data</div>
    <div v-else class="flex flex-col items-center gap-1.5 py-2">
      <button
        v-for="(item, idx) in display"
        :key="item.name"
        type="button"
        class="rounded text-center text-xs text-white py-2 px-2 truncate cursor-pointer transition hover:opacity-90 hover:ring-2 hover:ring-offset-1 hover:ring-outline-gray-3 focus:outline-none focus:ring-2 focus:ring-offset-1 focus:ring-outline-gray-4"
        :style="{
          width: widthFor(idx) + '%',
          background: item.color || '#6366f1',
        }"
        :title="`View employees: ${item.name} (${item.value})`"
        @click="onClick(item)"
      >
        {{ item.name }} ({{ item.value }})
      </button>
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
const emit = defineEmits(['select'])

const display = computed(() => [...props.items].sort((a, b) => a.value - b.value))

function widthFor(idx) {
  const n = display.value.length || 1
  return 40 + Math.round((idx / Math.max(n - 1, 1)) * 55)
}

function onClick(item) {
  if (!item?.name) return
  emit('select', item)
}
</script>
