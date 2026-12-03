<template>
  <div class="flex w-full flex-col gap-4 p-6 pb-10">
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h1 class="text-xl font-semibold text-ink-gray-9">Attendance</h1>
        <p class="text-sm text-ink-gray-6">Monthly attendance, late entry & shift breakup</p>
      </div>
      <Button variant="subtle" :loading="dashboard.loading" @click="reload">Refresh</Button>
    </div>

    <FilterBar
      v-model:model="filters"
      :fields="filterFields"
      @apply="reload"
      @reset="resetFilters"
    />

    <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
      <KpiCard label="Present" color="green" :value="m.present" sub="This month" />
      <KpiCard label="Absent" color="red" :value="m.absent" />
      <KpiCard label="Half Day" color="amber" :value="m.half_day" />
      <KpiCard label="On Leave" color="violet" :value="m.on_leave" />
      <KpiCard label="Late Entry" color="orange" :value="m.late_entry" />
      <KpiCard label="Early Exit" color="cyan" :value="m.early_exit" />
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 items-start gap-4">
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
      title="Recent Attendance"
      chart-key="recent"
      :url="CHART_URL"
      :items="data.recent"
      :filter-fields="chartFilterFields(['year', 'month', 'status', 'employee', 'department', 'location'])"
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

const CHART_URL = 'sapl.api.dashboard.attendance.get_chart'

const emptyFilters = () => ({ employee: '', department: '', location: '' })
const filters = ref(emptyFilters())
// Filters last sent to the server; charts merge their own filters on top of these
const appliedFilters = ref({})
const options = createResource({
  url: 'sapl.api.dashboard.attendance.get_filter_options',
  auto: true,
})
const dashboard = createResource({
  url: 'sapl.api.dashboard.attendance.get_dashboard',
  auto: true,
  makeParams: () => ({ filters: appliedFilters.value }),
})
const data = computed(() => dashboard.data || {})
const m = computed(() => data.value.metrics || {})

const fieldDefs = computed(() => ({
  employee: { key: 'employee', label: 'Employee Name', options: options.data?.employees || [] },
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  location: { key: 'location', label: 'Location', options: options.data?.locations || [] },
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  status: { key: 'status', label: 'Attendance Status', options: options.data?.statuses || [] },
  shift_type: { key: 'shift_type', label: 'Shift Type', options: options.data?.shift_types || [] },
  activity_type: {
    key: 'activity_type',
    label: 'Activity Type',
    options: options.data?.activity_types || [],
  },
}))
const filterFields = computed(() =>
  ['employee', 'department', 'location'].map((k) => fieldDefs.value[k]),
)
function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}

// Filters on each chart, picked from what its data can be sliced by. Year /
// Month default to the current month.
const charts = [
  {
    key: 'attendance_count',
    title: 'Attendance Count',
    filters: ['year', 'month', 'status', 'employee', 'department', 'location'],
  },
  {
    key: 'by_status',
    title: 'Attendance Status',
    filters: ['year', 'month', 'employee', 'department', 'location'],
  },
  {
    key: 'by_department',
    title: 'Department-wise Attendance',
    filters: ['year', 'month', 'status', 'employee', 'location'],
  },
  {
    key: 'shift_breakup',
    title: 'Shift Assignment Breakup',
    filters: ['year', 'month', 'employee', 'department', 'location'],
  },
  {
    key: 'timesheet_activity',
    title: 'Timesheet Activity Breakup',
    filters: ['year', 'month', 'employee', 'department', 'location'],
  },
  {
    key: 'department_timesheet_hours',
    title: 'Department-wise Timesheet Hours',
    filters: ['year', 'month', 'employee', 'location'],
  },
]

const cols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'attendance_date', label: 'Date' },
  { key: 'status', label: 'Status' },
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
