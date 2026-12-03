<template>
  <div
    class="flex flex-col rounded-lg border border-outline-gray-2 bg-surface-white"
    :class="collapsed ? 'self-start' : 'h-full'"
  >
    <div
      class="flex shrink-0 items-center justify-between gap-2 px-4 py-2.5"
      :class="{ 'border-b border-outline-gray-1': divided && !collapsed }"
    >
      <button class="flex min-w-0 items-center gap-2 text-left" @click="collapsed = !collapsed">
        <span class="truncate text-sm font-medium text-ink-gray-9">{{ title }}</span>
        <slot name="badge" />
      </button>
      <div class="flex shrink-0 items-center gap-1">
        <slot v-if="!collapsed" name="actions" />
        <Button
          size="sm"
          variant="ghost"
          :title="collapsed ? 'Expand' : 'Collapse'"
          @click="collapsed = !collapsed"
        >
          <template #icon>
            <LucideChevronDown v-if="collapsed" class="h-4 w-4" />
            <LucideChevronUp v-else class="h-4 w-4" />
          </template>
        </Button>
      </div>
    </div>
    <div v-show="!collapsed" class="flex flex-1 flex-col" :class="{ 'px-4 pb-4': !divided }">
      <slot />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import LucideChevronDown from '~icons/lucide/chevron-down'
import LucideChevronUp from '~icons/lucide/chevron-up'

// Card shell shared by all dashboard charts / tables: title + collapse toggle.
defineProps({
  title: String,
  // Draw a line under the header and let the body run edge to edge (tables)
  divided: { type: Boolean, default: false },
})

const collapsed = ref(false)
</script>
