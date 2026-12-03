<template>
  <component :is="bare ? 'div' : CardFrame" v-bind="bare ? {} : { title, divided: true }" class="w-full">
    <div class="w-full overflow-x-auto">
      <table class="w-full min-w-[640px] table-fixed text-sm">
        <thead>
          <tr class="text-left text-ink-gray-5 border-b border-outline-gray-1">
            <th
              v-for="c in columns"
              :key="c.key"
              class="px-4 py-2 font-medium whitespace-nowrap"
            >
              {{ c.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!rows?.length">
            <td :colspan="columns.length" class="px-4 py-6 text-ink-gray-5 text-center">No rows</td>
          </tr>
          <tr
            v-for="(row, i) in rows"
            :key="row.name || i"
            class="border-b border-outline-gray-1 last:border-0 hover:bg-surface-gray-1"
          >
            <td
              v-for="c in columns"
              :key="c.key"
              class="px-4 py-2 text-ink-gray-8 truncate"
              :title="String(format(row, c))"
            >
              <a
                v-if="c.href && row[c.key]"
                :href="c.href(row)"
                target="_blank"
                class="text-blue-600 hover:underline"
              >{{ format(row, c) }}</a>
              <span
                v-else-if="c.badges && c.badges[row[c.key]]"
                class="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium"
                :class="BADGE[c.badges[row[c.key]]]"
              >
                <span class="h-1.5 w-1.5 rounded-full bg-current" />{{ format(row, c) }}
              </span>
              <template v-else>{{ format(row, c) }}</template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </component>
</template>
<script setup>
import CardFrame from '@/components/dashboard/CardFrame.vue'
defineProps({
  title: String,
  columns: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  // Render only the table (no border / title), e.g. inside ChartPanel
  bare: { type: Boolean, default: false },
})
// Column option `badges: { value: color }` shows that value as a colored pill
const BADGE = {
  green: 'bg-surface-green-2 text-ink-green-3',
  blue: 'bg-surface-blue-2 text-ink-blue-3',
  red: 'bg-surface-red-2 text-ink-red-4',
  orange: 'bg-surface-amber-2 text-ink-amber-3',
  gray: 'bg-surface-gray-2 text-ink-gray-6',
}
function format(row, c) {
  const v = row[c.key]
  if (v == null || v === '') return '—'
  return v
}
</script>
