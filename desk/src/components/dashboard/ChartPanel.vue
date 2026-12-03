<template>
  <CardFrame :title="title">
    <template #badge>
      <Badge v-if="activeCount" theme="blue" size="sm">
        {{ activeCount }} filter{{ activeCount > 1 ? 's' : '' }}
      </Badge>
    </template>
    <template #actions>
      <div
        v-if="segments"
        class="mr-1 flex items-center gap-0.5 rounded-md bg-surface-gray-2 p-0.5"
        role="tablist"
      >
        <button
          v-for="opt in segmentOptions"
          :key="opt.value"
          role="tab"
          :aria-selected="segment === opt.value"
          class="flex items-center gap-1.5 whitespace-nowrap rounded px-2.5 py-1 text-xs font-medium transition-colors"
          :class="segment === opt.value
            ? 'bg-surface-white text-ink-gray-9 shadow-sm'
            : 'text-ink-gray-6 hover:text-ink-gray-8'"
          @click="segment = opt.value"
        >
          <span v-if="opt.color" class="h-1.5 w-1.5 rounded-full" :class="DOT[opt.color]" />
          {{ opt.label }}
          <span class="tabular-nums text-ink-gray-5">{{ opt.count }}</span>
        </button>
      </div>
      <Button
        v-if="filterFields.length"
        size="sm"
        :variant="showFilters || activeCount ? 'subtle' : 'ghost'"
        :title="showFilters ? 'Hide filters' : 'Show filters'"
        @click="showFilters = !showFilters"
      >
        <template #icon><LucideFilter class="h-4 w-4" /></template>
      </Button>
    </template>

    <div v-if="showFilters" class="-mx-4 mb-3 border-y border-outline-gray-1 bg-surface-gray-1 px-4 py-3">
      <FilterBar v-model:model="local" :fields="filterFields" compact @reset="local = {}" />
    </div>
    <div class="relative flex-1">
      <div v-if="chart.loading" class="absolute inset-0 z-10 flex items-center justify-center bg-surface-white/60">
        <LoadingIndicator class="h-5 w-5 text-ink-gray-5" />
      </div>
      <slot :items="shownItems">
        <BarList :items="shownItems" bare />
      </slot>
    </div>
  </CardFrame>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, Button, LoadingIndicator, createResource } from 'frappe-ui'
import LucideFilter from '~icons/lucide/filter'
import BarList from '@/components/dashboard/BarList.vue'
import CardFrame from '@/components/dashboard/CardFrame.vue'
import FilterBar from '@/components/dashboard/FilterBar.vue'
import { cleanFilters } from '@/components/dashboard/filters'

// A collapsible dashboard card with its own filters. Without chart filters it
// shows `items` from the page-level dashboard call; once any chart filter is
// set it fetches its data from `url` with page filters + chart filters merged.
const props = defineProps({
  title: String,
  chartKey: { type: String, required: true },
  url: { type: String, required: true },
  items: { type: Array, default: () => [] },
  filterFields: { type: Array, default: () => [] },
  globalFilters: { type: Object, default: () => ({}) },
  // Quick tabs over the rows, e.g. { key: 'progress', options: [{ value: 'Joined', label: 'Joined', color: 'green' }] }
  segments: { type: Object, default: null },
})

const DOT = {
  green: 'bg-green-500',
  blue: 'bg-blue-500',
  red: 'bg-red-500',
  orange: 'bg-orange-500',
  gray: 'bg-gray-500',
}
const segment = ref('')

const showFilters = ref(false)
const local = ref({})

const activeLocal = computed(() => cleanFilters(local.value))
const activeCount = computed(() => Object.keys(activeLocal.value).length)

const chart = createResource({
  url: props.url,
  makeParams: () => ({
    chart: props.chartKey,
    filters: { ...cleanFilters(props.globalFilters), ...activeLocal.value },
  }),
})

const baseItems = computed(() => (activeCount.value ? chart.data || [] : props.items || []))

const segmentOptions = computed(() => {
  if (!props.segments) return []
  const rows = baseItems.value
  const { key, options, allLabel = 'All' } = props.segments
  return [
    { value: '', label: allLabel, count: rows.length },
    ...options.map((o) => ({ ...o, count: rows.filter((r) => r[key] === o.value).length })),
  ]
})

const shownItems = computed(() =>
  props.segments && segment.value
    ? baseItems.value.filter((r) => r[props.segments.key] === segment.value)
    : baseItems.value,
)

function refresh() {
  if (activeCount.value) chart.reload()
}

watch(activeLocal, refresh, { deep: true })
// Page-level reload (Apply / Refresh) hands us new items; refetch our own view too
watch(() => props.items, refresh)
</script>
