<template>
  <div class="flex flex-wrap gap-2 items-end">
    <div
      v-for="f in fields"
      :key="f.key"
      class="flex flex-col gap-1"
      :class="compact ? 'min-w-[140px] w-[160px]' : 'min-w-[180px] w-[240px]'"
    >
      <Autocomplete
        :label="f.label"
        :options="selectOptions(f)"
        :model-value="selectedOption(f)"
        :multiple="!!f.multiple"
        :placeholder="f.multiple ? 'Select…' : 'All'"
        :max-options="1000"
        @update:model-value="(v) => update(f.key, v, !!f.multiple)"
      />
    </div>
    <Button v-if="!compact" variant="subtle" @click="$emit('apply')">Apply</Button>
    <Button variant="ghost" @click="$emit('reset')">{{ compact ? 'Clear' : 'Reset' }}</Button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Autocomplete, Button } from 'frappe-ui'

const props = defineProps({
  fields: { type: Array, default: () => [] },
  model: { type: Object, default: () => ({}) },
  // Smaller fields and no Apply button (changes apply immediately)
  compact: { type: Boolean, default: false },
})
const emit = defineEmits(['update:model', 'apply', 'reset'])

const localModel = computed(() => props.model || {})

function selectOptions(f) {
  const opts = []
  if (!f.multiple) {
    opts.push({ label: 'All', value: '' })
  }
  for (const o of f.options || []) {
    if (typeof o === 'string') {
      if (o === '') continue
      opts.push({ label: o, value: o })
    } else {
      const value = o.value ?? o.name ?? ''
      const label = o.label || o.name || String(value)
      if (value === '' && label === 'All') continue
      opts.push({ label, value })
    }
  }
  return opts
}

function selectedOption(f) {
  const opts = selectOptions(f)
  const current = localModel.value[f.key]

  if (f.multiple) {
    const values = Array.isArray(current) ? current : current ? [current] : []
    return values
      .map((v) => opts.find((o) => o.value === v) || { label: String(v), value: v })
      .filter((o) => o.value !== '')
  }

  return opts.find((o) => o.value === (current ?? '')) || opts[0]
}

function update(key, option, multiple) {
  let value
  if (multiple) {
    const list = Array.isArray(option) ? option : option ? [option] : []
    value = list
      .map((o) => (o && typeof o === 'object' ? o.value : o))
      .filter((v) => v !== null && v !== undefined && String(v).trim() !== '')
  } else if (option && typeof option === 'object') {
    value = option.value ?? ''
  } else {
    value = option ?? ''
  }
  emit('update:model', { ...localModel.value, [key]: value })
}
</script>
