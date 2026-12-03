<template>
  <div class="flex w-full flex-col gap-4 p-6 pb-10">
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h1 class="text-xl font-semibold text-ink-gray-9">Human Resource</h1>
        <p class="text-sm text-ink-gray-6">Monthly workforce, distribution & organization view</p>
      </div>
      <div class="flex gap-2">
        <Button variant="subtle" @click="open(data.actions?.holiday_list_url)">Holiday List</Button>
        <Button variant="subtle" @click="open(data.actions?.policy_upload_url)">Upload Policy</Button>
        <Button variant="subtle" :loading="dashboard.loading" @click="reload">Refresh</Button>
      </div>
    </div>

    <FilterBar
      v-model:model="filters"
      :fields="filterFields"
      @apply="reload"
      @reset="resetFilters"
    />

    <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
      <KpiCard label="Current Employees" color="blue" :value="m.current_employees" />
      <KpiCard
        label="New Joiners" color="green" :value="m.new_joiners"
        :sub="`${m.joined ?? 0} joined · ${m.will_join ?? 0} yet to join`"
      />
      <KpiCard
        label="Leavers" color="red" :value="m.leavers"
        :sub="`${m.left ?? 0} left · ${m.will_leave ?? 0} will leave`"
      />
      <KpiCard label="Long Leaves" color="pink" :value="m.long_leaves" sub="Incl. maternity" />
      <KpiCard label="Next Month Joiners" color="teal" :value="m.next_month_joiners" />
      <KpiCard label="Next Month Leavers" color="orange" :value="m.next_month_leavers" />
      <KpiCard label="New Hires (Year)" color="cyan" :value="m.new_hires_year" />
      <KpiCard label="Exits (Year)" color="red" :value="m.exits_year" />
      <KpiCard label="Joining (Quarter)" color="green" :value="m.joining_quarter" />
      <KpiCard label="Relieving (Quarter)" color="amber" :value="m.relieving_quarter" />
      <KpiCard label="On Leave Today" color="violet" :value="m.on_leave_today" />
      <KpiCard label="Pending Approvals" color="purple" :value="(m.pending_leaves||0)+(m.pending_expenses||0)" :sub="(m.pending_leaves||0)+' leaves · '+(m.pending_expenses||0)+' expenses'" />
    </div>

    <div v-for="(row, i) in tableRows" :key="i" class="grid grid-cols-1 items-start gap-4" :class="{ 'lg:grid-cols-2': row.length > 1 }">
      <ChartPanel
        v-for="t in row"
        :key="t.key"
        :title="t.title"
        :chart-key="t.key"
        :url="CHART_URL"
        :items="data[t.key]"
        :filter-fields="chartFilterFields(t.filters)"
        :global-filters="appliedFilters"
        :segments="t.segments"
      >
        <template #default="{ items }">
          <DataTable :columns="t.columns" :rows="items" bare />
        </template>
      </ChartPanel>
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
      >
        <template v-if="c.type" #default="{ items }">
          <Pyramid v-if="c.type === 'pyramid'" :items="items" bare @select="openDesignationEmployees" />
          <DualMetricList v-else :items="items" bare />
        </template>
      </ChartPanel>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, createResource } from 'frappe-ui'
import ChartPanel from '@/components/dashboard/ChartPanel.vue'
import DataTable from '@/components/dashboard/DataTable.vue'
import DualMetricList from '@/components/dashboard/DualMetricList.vue'
import FilterBar from '@/components/dashboard/FilterBar.vue'
import KpiCard from '@/components/dashboard/KpiCard.vue'
import Pyramid from '@/components/dashboard/Pyramid.vue'
import { cleanFilters } from '@/components/dashboard/filters'

const CHART_URL = 'sapl.api.dashboard.human_resource.get_chart'

const emptyFilters = () => ({
  location: '',
  gender: '',
  department: '',
  designation: '',
})
const filters = ref(emptyFilters())
// Filters last sent to the server; charts merge their own filters on top of these
const appliedFilters = ref({})

const options = createResource({
  url: 'sapl.api.dashboard.human_resource.get_filter_options',
  auto: true,
})

const dashboard = createResource({
  url: 'sapl.api.dashboard.human_resource.get_dashboard',
  auto: true,
  makeParams: () => ({ filters: appliedFilters.value }),
})

const data = computed(() => dashboard.data || {})
const m = computed(() => data.value.metrics || {})

const fieldDefs = computed(() => ({
  location: { key: 'location', label: 'Location', options: options.data?.locations || [] },
  gender: { key: 'gender', label: 'Gender', options: options.data?.genders || [] },
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  designation: { key: 'designation', label: 'Designation', options: options.data?.designations || [] },
  employment_type: {
    key: 'employment_type',
    label: 'Employment Type',
    options: options.data?.employment_types || [],
  },
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  leave_type: { key: 'leave_type', label: 'Leave Type', options: options.data?.leave_types || [] },
  approval_status: {
    key: 'approval_status',
    label: 'Approval',
    options: options.data?.approval_statuses || ['Approved', 'Pending'],
  },
}))

const filterFields = computed(() =>
  ['location', 'gender', 'department', 'designation'].map((k) => fieldDefs.value[k]),
)

function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}

// Filters on each chart, picked from what its data can be sliced by; the
// dimension a chart groups by is left out (no Gender filter on Gender Diversity).
const charts = [
  {
    key: 'designation_pyramid',
    title: 'Designation Pyramid',
    type: 'pyramid',
    filters: ['location', 'department', 'gender', 'employment_type'],
  },
  {
    // Year shows that year's 12 months instead of the last 6
    key: 'hiring_vs_attrition',
    title: 'Hiring vs Attrition',
    type: 'dual',
    filters: ['year', 'location', 'department', 'designation', 'gender'],
  },
  {
    key: 'by_age',
    title: 'Employees by Age',
    filters: ['location', 'department', 'designation', 'gender', 'employment_type'],
  },
  {
    key: 'by_gender',
    title: 'Gender Diversity',
    filters: ['location', 'department', 'designation', 'employment_type'],
  },
  { key: 'by_type', title: 'Employees by Type', filters: ['location', 'department', 'designation', 'gender'] },
  {
    key: 'by_branch',
    title: 'Employees by Branch',
    filters: ['location', 'department', 'designation', 'gender', 'employment_type'],
  },
  {
    key: 'by_location',
    title: 'Location-wise',
    filters: ['department', 'designation', 'gender', 'employment_type'],
  },
  {
    key: 'by_department',
    title: 'Department-wise',
    filters: ['location', 'designation', 'gender', 'employment_type'],
  },
  {
    key: 'by_designation',
    title: 'Designation-wise',
    filters: ['location', 'department', 'gender', 'employment_type'],
  },
]

const joinerCols = [
  { key: 'employee_name', label: 'Name' },
  { key: 'date_of_joining', label: 'DOJ' },
  { key: 'progress', label: 'Status', badges: { Joined: 'green', 'Yet to Join': 'blue' } },
  { key: 'manager', label: 'Manager' },
  { key: 'designation', label: 'Designation' },
  { key: 'location', label: 'Location' },
  { key: 'branch', label: 'Branch' },
]
const leaverCols = [
  { key: 'employee_name', label: 'Name' },
  { key: 'manager', label: 'Manager' },
  { key: 'relieving_date', label: 'Last Working Date' },
  { key: 'progress', label: 'Status', badges: { Left: 'red', 'Will Leave': 'orange' } },
  { key: 'designation', label: 'Designation' },
]
const leaveCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'department', label: 'Department' },
  { key: 'leave_type', label: 'Leave Type' },
  { key: 'from_date', label: 'From' },
  { key: 'to_date', label: 'To' },
  { key: 'total_leave_days', label: 'Days' },
  { key: 'leave_state', label: 'Status' },
  { key: 'approval_status', label: 'Approval' },
]

const PEOPLE_FILTERS = ['location', 'department', 'designation', 'gender']
// All / done / upcoming tabs on the current-month lists, split at today's date
const JOINER_TABS = {
  key: 'progress',
  options: [
    { value: 'Joined', label: 'Joined', color: 'green' },
    { value: 'Yet to Join', label: 'Yet to Join', color: 'blue' },
  ],
}
const LEAVER_TABS = {
  key: 'progress',
  options: [
    { value: 'Left', label: 'Left', color: 'red' },
    { value: 'Will Leave', label: 'Will Leave', color: 'orange' },
  ],
}
// Year / Month pick another period; without them these show the current month
const tableRows = [
  [{ key: 'new_joiners', title: 'New Joiners', columns: joinerCols, segments: JOINER_TABS, filters: ['year', 'month', ...PEOPLE_FILTERS] }],
  [{ key: 'leavers', title: 'Leavers', columns: leaverCols, segments: LEAVER_TABS, filters: ['year', 'month', ...PEOPLE_FILTERS] }],
  [
    {
      key: 'long_leaves',
      title: 'Long Leaves / Maternity',
      columns: leaveCols,
      filters: ['leave_type', 'approval_status', ...PEOPLE_FILTERS],
    },
  ],
  [
    { key: 'next_month_joiners', title: 'Next Month Joiners', columns: joinerCols, filters: PEOPLE_FILTERS },
    { key: 'next_month_leavers', title: 'Next Month Leavers', columns: leaverCols, filters: PEOPLE_FILTERS },
  ],
]

function reload() {
  appliedFilters.value = cleanFilters(filters.value)
  dashboard.reload()
}
function resetFilters() {
  filters.value = emptyFilters()
  reload()
}
function open(url) {
  if (url) window.location.href = url
}

function openDesignationEmployees(item) {
  if (!item?.name) return
  const params = new URLSearchParams({
    status: 'Active',
    designation: item.name,
  })
  window.location.href = `/app/employee?${params.toString()}`
}
</script>
