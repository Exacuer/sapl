<template>
  <div class="flex w-full flex-col gap-4 p-6 pb-10">
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h1 class="text-xl font-semibold text-ink-gray-9">Expense Claims</h1>
        <p class="text-sm text-ink-gray-6">Monthly claims, advances & department spend</p>
      </div>
      <Button variant="subtle" :loading="dashboard.loading" @click="reload">Refresh</Button>
    </div>

    <FilterBar
      v-model:model="filters"
      :fields="filterFields"
      @apply="reload"
      @reset="resetFilters"
    />

    <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
      <KpiCard label="Claims (Month)" color="blue" :value="m.total_claims" />
      <KpiCard label="Approved" color="green" :value="m.approved" />
      <KpiCard label="Rejected" color="red" :value="m.rejected" />
      <KpiCard label="Draft" color="gray" :value="m.draft" />
      <KpiCard label="Total Amount" color="violet" :value="amount" />
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 items-start gap-4">
      <ChartPanel
        v-for="c in charts"
        :key="c.key"
        :title="c.title"
        :chart-key="c.key"
        :url="CHART_URL"
        :items="data[c.key]"
        :filter-fields="chartFilterFields(c.filters)"
        :global-filters="appliedFilters"
      />
    </div>

    <ChartPanel
      title="Recent Claims"
      chart-key="recent"
      :url="CHART_URL"
      :items="data.recent"
      :filter-fields="chartFilterFields(['year', 'month', 'approval_status', 'expense_type', 'department', 'employee'])"
      :global-filters="appliedFilters"
    >
      <template #default="{ items }">
        <DataTable :columns="cols" :rows="items" bare />
      </template>
    </ChartPanel>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, createResource } from 'frappe-ui'
import ChartPanel from '@/components/dashboard/ChartPanel.vue'
import DataTable from '@/components/dashboard/DataTable.vue'
import FilterBar from '@/components/dashboard/FilterBar.vue'
import KpiCard from '@/components/dashboard/KpiCard.vue'
import { cleanFilters } from '@/components/dashboard/filters'

const CHART_URL = 'sapl.api.dashboard.expense_claims.get_chart'

const emptyFilters = () => ({ department: '', approval_status: '' })
const filters = ref(emptyFilters())
// Filters last sent to the server; charts merge their own filters on top of these
const appliedFilters = ref({})
const options = createResource({
  url: 'sapl.api.dashboard.expense_claims.get_filter_options',
  auto: true,
})
const dashboard = createResource({
  url: 'sapl.api.dashboard.expense_claims.get_dashboard',
  auto: true,
  makeParams: () => ({ filters: appliedFilters.value }),
})
const data = computed(() => dashboard.data || {})
const m = computed(() => data.value.metrics || {})
const amount = computed(() => {
  const v = Number(m.value.total_amount || 0)
  return v.toLocaleString(undefined, { maximumFractionDigits: 0 })
})

const fieldDefs = computed(() => ({
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  approval_status: {
    key: 'approval_status',
    label: 'Approval Status',
    options: ['Draft', 'Approved', 'Rejected'],
  },
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  expense_type: { key: 'expense_type', label: 'Expense Type', options: options.data?.expense_types || [] },
  employee: { key: 'employee', label: 'Employee', options: options.data?.employees || [] },
}))
const filterFields = computed(() => ['department', 'approval_status'].map((k) => fieldDefs.value[k]))
function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}

// Filters on each chart, picked from what its data can be sliced by. Year /
// Month default to the current month.
const charts = [
  {
    key: 'by_type',
    title: 'Claims by Type',
    filters: ['year', 'month', 'approval_status', 'department', 'employee'],
  },
  {
    key: 'by_department',
    title: 'Department-wise',
    filters: ['year', 'month', 'approval_status', 'expense_type', 'employee'],
  },
  {
    key: 'by_status',
    title: 'Status',
    filters: ['year', 'month', 'expense_type', 'department', 'employee'],
  },
  {
    key: 'advance_status',
    title: 'Employee Advance Status',
    filters: ['year', 'month', 'department', 'employee'],
  },
]

const cols = [
  { key: 'name', label: 'Claim' },
  { key: 'employee_name', label: 'Employee' },
  { key: 'approval_status', label: 'Approval' },
  { key: 'status', label: 'Status' },
  { key: 'total_claimed_amount', label: 'Amount' },
  { key: 'department', label: 'Department' },
]
function reload() {
  appliedFilters.value = cleanFilters(filters.value)
  dashboard.reload()
}
function resetFilters() {
  filters.value = emptyFilters()
  reload()
}
</script>
