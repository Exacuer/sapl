<template>
  <div class="flex w-full flex-col gap-5 p-6 pb-10">
    <div class="flex items-start justify-between gap-4">
      <div class="min-w-0">
        <h1 class="text-xl font-semibold text-ink-gray-9">Employee Lifecycle</h1>
        <p class="text-sm text-ink-gray-6">Onboarding, separations, promotions & transfers</p>
      </div>
      <Button
        class="shrink-0"
        variant="subtle"
        :loading="dashboard.loading"
        @click="dashboard.reload()"
      >
        Refresh
      </Button>
    </div>

    <div class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
      <KpiCard label="Onboardings" color="green" :value="m.onboardings" sub="This year" />
      <KpiCard label="Separations" color="red" :value="m.separations" sub="This year" />
      <KpiCard label="Promotions" color="violet" :value="m.promotions" sub="This year" />
      <KpiCard label="Transfers" color="blue" :value="m.transfers" sub="This year" />
      <KpiCard label="Trainings" color="teal" :value="m.trainings" sub="This year" />
    </div>

    <div class="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
      <ChartPanel
        v-for="c in charts"
        :key="c.key"
        :title="c.title"
        :chart-key="c.key"
        :url="CHART_URL"
        :items="data[c.key]"
        :filter-fields="chartFilterFields(c.filters)"
      />
    </div>

    <div class="flex flex-col gap-4">
      <ChartPanel
        v-for="t in tables"
        :key="t.key"
        :title="t.title"
        :chart-key="t.key"
        :url="CHART_URL"
        :items="data[t.key]"
        :filter-fields="chartFilterFields(t.filters)"
      >
        <template #default="{ items }">
          <DataTable :columns="t.columns" :rows="items" bare />
        </template>
      </ChartPanel>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Button, createResource } from 'frappe-ui'
import ChartPanel from '@/components/dashboard/ChartPanel.vue'
import DataTable from '@/components/dashboard/DataTable.vue'
import KpiCard from '@/components/dashboard/KpiCard.vue'

const dashboard = createResource({
  url: 'sapl.api.dashboard.employee_lifecycle.get_dashboard',
  auto: true,
})
const data = computed(() => dashboard.data || {})
const m = computed(() => data.value.metrics || {})

const CHART_URL = 'sapl.api.dashboard.employee_lifecycle.get_chart'
const options = createResource({
  url: 'sapl.api.dashboard.employee_lifecycle.get_filter_options',
  auto: true,
})

// Year / Month apply to each record's own date (joining, resignation,
// promotion, transfer, grievance or training date).
const fieldDefs = computed(() => ({
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  designation: { key: 'designation', label: 'Designation', options: options.data?.designations || [] },
  boarding_status: { key: 'status', label: 'Status', options: options.data?.boarding_statuses || [] },
  grievance_status: { key: 'status', label: 'Status', options: options.data?.grievance_statuses || [] },
  event_status: { key: 'status', label: 'Event Status', options: options.data?.event_statuses || [] },
}))
function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}

const charts = [
  {
    key: 'grievance_type',
    title: 'Grievance Type',
    filters: ['year', 'month', 'designation', 'grievance_status'],
  },
  { key: 'training_type', title: 'Training Type', filters: ['year', 'month', 'event_status'] },
  // Year-on-year charts already span every year, so no Year / Month filter
  { key: 'yoy_promotions', title: 'Y-O-Y Promotions', filters: ['department'] },
  { key: 'yoy_transfers', title: 'Y-O-Y Transfers', filters: ['department'] },
]

const onboardCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'date_of_joining', label: 'DOJ' },
  { key: 'department', label: 'Department' },
  { key: 'designation', label: 'Designation' },
  { key: 'boarding_status', label: 'Status' },
]
const sepCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'resignation_letter_date', label: 'Resignation Date' },
  { key: 'department', label: 'Department' },
  { key: 'boarding_status', label: 'Status' },
]
const promoCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'promotion_date', label: 'Date' },
  { key: 'current_designation', label: 'From' },
  { key: 'new_designation', label: 'To' },
]
const transferCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'transfer_date', label: 'Date' },
  { key: 'company', label: 'From Company' },
  { key: 'new_company', label: 'To Company' },
]

const tables = [
  {
    key: 'onboardings',
    title: 'Onboardings',
    columns: onboardCols,
    filters: ['year', 'month', 'department', 'designation', 'boarding_status'],
  },
  {
    key: 'separations',
    title: 'Separations',
    columns: sepCols,
    filters: ['year', 'month', 'department', 'designation', 'boarding_status'],
  },
  { key: 'promotions', title: 'Promotions', columns: promoCols, filters: ['year', 'month', 'department'] },
  { key: 'transfers', title: 'Transfers', columns: transferCols, filters: ['year', 'month', 'department'] },
]
</script>
