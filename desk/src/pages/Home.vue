<template>
  <div class="flex w-full flex-col gap-6 p-6 pb-10">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold text-ink-gray-9">Welcome to Sapl HR</h1>
        <p class="text-sm text-ink-gray-6 mt-1">
          Live workforce overview and module dashboards.
        </p>
      </div>
      <Button variant="subtle" :loading="overview.loading" @click="overview.reload()">Refresh</Button>
    </div>

    <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
      <KpiCard label="Total Employees" color="blue" :value="m.total_employees" sub="Active headcount" />
      <KpiCard label="Present Today" color="green" :value="m.present_today" :sub="(m.attendance_rate || 0) + '% rate'" />
      <KpiCard label="On Leave Today" color="amber" :value="m.on_leave" />
      <KpiCard
        label="Pending Approvals" color="violet"
        :value="m.total_pending"
        :sub="(m.pending_leaves || 0) + ' leaves · ' + (m.pending_expenses || 0) + ' expenses'"
      />
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 items-start gap-4">
      <ChartPanel
        title="Department Distribution"
        chart-key="department_health"
        :url="CHART_URL"
        :items="data.department_health"
        :filter-fields="chartFilterFields(['location', 'gender', 'designation', 'employment_type'])"
      />
      <ChartPanel
        title="Recent Leave Applications"
        chart-key="recent_leaves"
        :url="CHART_URL"
        :items="data.recent_leaves"
        :filter-fields="chartFilterFields(['year', 'month', 'leave_type', 'leave_status', 'department'])"
      >
        <template #default="{ items }">
          <DataTable :columns="leaveCols" :rows="items" bare />
        </template>
      </ChartPanel>
    </div>

    <div>
      <div class="text-sm font-medium text-ink-gray-9 mb-3">Dashboards</div>
      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        <button
          v-for="card in cards"
          :key="card.name"
          class="text-left rounded-lg border border-outline-gray-2 bg-surface-white p-5 hover:border-outline-gray-4 hover:shadow-sm transition"
          @click="$router.push({ name: card.name })"
        >
          <div class="text-base font-semibold text-ink-gray-9">{{ card.title }}</div>
          <div class="text-sm text-ink-gray-6 mt-1">{{ card.desc }}</div>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Button, createResource } from 'frappe-ui'
import ChartPanel from '@/components/dashboard/ChartPanel.vue'
import DataTable from '@/components/dashboard/DataTable.vue'
import KpiCard from '@/components/dashboard/KpiCard.vue'

const overview = createResource({
  url: 'sapl.api.dashboard.overview.get_dashboard',
  auto: true,
})
const data = computed(() => overview.data || {})
const m = computed(() => data.value.metrics || {})

const CHART_URL = 'sapl.api.dashboard.overview.get_chart'
const options = createResource({
  url: 'sapl.api.dashboard.overview.get_filter_options',
  auto: true,
})
const fieldDefs = computed(() => ({
  location: { key: 'location', label: 'Location', options: options.data?.locations || [] },
  gender: { key: 'gender', label: 'Gender', options: options.data?.genders || [] },
  designation: { key: 'designation', label: 'Designation', options: options.data?.designations || [] },
  employment_type: {
    key: 'employment_type',
    label: 'Employment Type',
    options: options.data?.employment_types || [],
  },
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  leave_type: { key: 'leave_type', label: 'Leave Type', options: options.data?.leave_types || [] },
  leave_status: { key: 'status', label: 'Status', options: options.data?.leave_statuses || [] },
}))
function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}
const leaveCols = [
  { key: 'employee_name', label: 'Employee' },
  { key: 'leave_type', label: 'Type' },
  { key: 'from_date', label: 'From' },
  { key: 'to_date', label: 'To' },
  { key: 'status', label: 'Status' },
]

const cards = [
  { name: 'Recruitment', title: 'Recruitment', desc: 'Pipeline, agency performance & interview stages.' },
  { name: 'HumanResource', title: 'Human Resource', desc: 'Monthly workforce, pyramid & distribution.' },
  { name: 'EmployeeLifecycle', title: 'Employee Lifecycle', desc: 'Onboarding, promotions, transfers.' },
  { name: 'Attendance', title: 'Attendance', desc: 'Present/absent, shifts & timesheets.' },
  { name: 'ExpenseClaims', title: 'Expense Claims', desc: 'Claims, advances & department spend.' },
]
</script>
