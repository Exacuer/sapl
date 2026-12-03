<template>
  <div class="flex w-full flex-col gap-4 p-6 pb-10">
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h1 class="text-xl font-semibold text-ink-gray-9">Recruitment</h1>
        <p class="text-sm text-ink-gray-6">Job applicants, agency performance & interview stages</p>
      </div>
      <Button variant="subtle" :loading="dashboard.loading" @click="reload">Refresh</Button>
    </div>

    <FilterBar
      v-model:model="filters"
      :fields="filterFields"
      @apply="reload"
      @reset="resetFilters"
    />

    <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
      <KpiCard label="Job Openings" :value="m.job_openings" sub="Currently open positions" color="blue" />
      <KpiCard label="Applicants" :value="m.applicants_this_month" sub="This month" color="violet" />
      <KpiCard label="Open Applicants" :value="m.open_applicants" sub="In pipeline" color="amber" />
      <KpiCard label="Accepted" :value="m.accepted" sub="Applicants accepted" color="green" />
      <KpiCard label="Rejected" :value="m.rejected" sub="Applicants rejected" color="red" />
      <KpiCard label="Job Offers" :value="m.job_offers_this_month" sub="This month" color="cyan" />
      <KpiCard label="Applicant → Hire" :value="m.applicant_to_hire_pct" suffix="%" sub="Conversion rate" color="teal" />
      <KpiCard label="Offer Acceptance" :value="m.offer_acceptance_rate" suffix="%" sub="Offers accepted" color="purple" />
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
      title="Job Applicants"
      chart-key="recent_applicants"
      :url="CHART_URL"
      :items="data.recent_applicants"
      :filter-fields="chartFilterFields(applicantTableFilters)"
      :global-filters="appliedFilters"
    >
      <template #default="{ items }">
        <DataTable :columns="applicantColumns" :rows="items" bare />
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

const CHART_URL = 'sapl.api.dashboard.recruitment.get_chart'

const emptyFilters = () => ({
  gender: '',
  location: '',
  year: '',
  month: '',
  job_opening: '',
  agency_name: [],
  status: '',
  manager: '',
})

const filters = ref(emptyFilters())
// Filters last sent to the server; charts merge their own filters on top of these
const appliedFilters = ref({})

const options = createResource({
  url: 'sapl.api.dashboard.recruitment.get_filter_options',
  auto: true,
})

const dashboard = createResource({
  url: 'sapl.api.dashboard.recruitment.get_dashboard',
  auto: true,
  makeParams: () => ({ filters: appliedFilters.value }),
})

const data = computed(() => dashboard.data || {})
const m = computed(() => data.value.metrics || {})

// Filters offered on each chart, picked from what the chart's data can be
// sliced by. The dimension a chart groups by is usually left out; Agency
// Performance keeps Agency Name to compare chosen agencies. Year / Month apply to the applicant's
// application date, an interview's scheduled date, an offer's offer date or an
// opening's posted date depending on the chart.
const charts = [
  {
    key: 'agency_performance',
    title: 'Agency Performance',
    filters: ['agency_name', 'year', 'month', 'location', 'job_opening', 'status', 'manager'],
  },
  {
    key: 'interview_stages',
    title: 'Interview Tracking (Stages)',
    filters: ['position', 'year', 'month', 'interview_status', 'interviewer', 'manager'],
  },
  {
    key: 'pipeline',
    title: 'Applicant Pipeline / Status',
    filters: ['year', 'month', 'location', 'job_opening', 'agency_name', 'manager'],
  },
  {
    key: 'interview_status',
    title: 'Interview Status',
    filters: ['interview_round', 'position', 'year', 'month', 'interviewer', 'manager'],
  },
  {
    key: 'offer_status',
    title: 'Job Offer Status',
    filters: ['year', 'month', 'location', 'designation', 'manager'],
  },
  {
    key: 'by_gender',
    title: 'By Gender',
    filters: ['year', 'month', 'location', 'job_opening', 'agency_name', 'status', 'manager'],
  },
  {
    key: 'by_location',
    title: 'By Location',
    filters: ['year', 'month', 'job_opening', 'agency_name', 'status', 'gender', 'manager'],
  },
  {
    key: 'by_country',
    title: 'By Country',
    filters: ['year', 'month', 'job_opening', 'agency_name', 'status', 'gender'],
  },
  {
    key: 'by_job_opening',
    title: 'By Job Opening',
    filters: ['year', 'month', 'location', 'agency_name', 'status', 'gender', 'manager'],
  },
  {
    // Month would collapse the trend to a single bar, so only Year is offered
    key: 'application_frequency',
    title: 'Application Frequency',
    filters: ['year', 'location', 'job_opening', 'agency_name', 'status', 'gender', 'manager'],
  },
  {
    key: 'department_openings',
    title: 'Department-wise Openings',
    filters: ['opening_status', 'year', 'location', 'manager'],
  },
  {
    key: 'designation_openings',
    title: 'Designation-wise Openings',
    filters: ['opening_status', 'year', 'location', 'department', 'manager'],
  },
]

const applicantTableFilters = [
  'year',
  'month',
  'location',
  'job_opening',
  'agency_name',
  'status',
  'gender',
  'manager',
]

const fieldDefs = computed(() => ({
  gender: { key: 'gender', label: 'Gender', options: options.data?.genders || ['Male', 'Female', 'Others'] },
  location: { key: 'location', label: 'Location', options: options.data?.locations || [] },
  year: { key: 'year', label: 'Year', options: options.data?.years || [] },
  month: { key: 'month', label: 'Month', options: options.data?.months || [] },
  job_opening: {
    key: 'job_opening',
    label: 'Job Opening',
    options: (options.data?.job_openings || []).map((j) => ({
      label: j.job_title || j.name,
      value: j.name,
    })),
  },
  agency_name: {
    key: 'agency_name',
    label: 'Agency Name',
    multiple: true,
    options: options.data?.agencies || [],
  },
  status: { key: 'status', label: 'Current Status', options: options.data?.statuses || [] },
  manager: { key: 'manager', label: 'Manager', options: options.data?.managers || [] },
  interview_round: {
    key: 'interview_round',
    label: 'Interview Stage',
    options: options.data?.interview_rounds || [],
  },
  interview_status: {
    key: 'interview_status',
    label: 'Interview Status',
    options: options.data?.interview_statuses || [],
  },
  position: { key: 'position', label: 'Position', options: options.data?.positions || [] },
  interviewer: { key: 'interviewer', label: 'Interviewer', options: options.data?.interviewers || [] },
  designation: { key: 'designation', label: 'Designation', options: options.data?.offer_designations || [] },
  department: { key: 'department', label: 'Department', options: options.data?.departments || [] },
  opening_status: {
    key: 'opening_status',
    label: 'Opening Status',
    options: options.data?.opening_statuses || ['Open', 'Closed'],
  },
}))

const filterFields = computed(() =>
  ['location', 'year', 'month', 'status', 'manager', 'gender', 'job_opening', 'agency_name'].map(
    (k) => fieldDefs.value[k],
  ),
)

function chartFilterFields(keys) {
  return keys.map((k) => fieldDefs.value[k])
}

const applicantColumns = [
  { key: 'applicant_name', label: 'Applicant' },
  { key: 'job_title', label: 'Job Opening' },
  { key: 'status', label: 'Status' },
  { key: 'gender', label: 'Gender' },
  { key: 'location', label: 'Location' },
  { key: 'agency', label: 'Agency' },
  { key: 'current_interview_round', label: 'Interview Stage' },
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
