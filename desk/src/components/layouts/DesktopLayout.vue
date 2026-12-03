<template>
  <div class="flex h-screen w-screen overflow-hidden">
    <Sidebar
      v-model:collapsed="isCollapsed"
      :header="{
        title: 'Sapl HR',
        subtitle: authStore.userName || authStore.userId,
        menuItems: headerMenuItems,
      }"
      :sections="sections"
    />
    <div class="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-surface-white">
      <header
        class="z-10 flex h-12 shrink-0 items-center justify-between border-b border-outline-gray-1 bg-surface-white px-4"
      >
        <div class="text-base font-medium text-ink-gray-9">
          {{ title }}
        </div>
        <Button variant="ghost" @click="authStore.logout">Logout</Button>
      </header>
      <main class="min-h-0 flex-1 overflow-y-auto overflow-x-hidden">
        <slot />
      </main>
    </div>
  </div>
</template>

<script setup>
import { useAuthStore } from '@/stores/auth'
import { Button, Sidebar } from 'frappe-ui'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import LucideCalendarCheck from '~icons/lucide/calendar-check'
import LucideHome from '~icons/lucide/home'
import LucideLogOut from '~icons/lucide/log-out'
import LucideLayoutDashboard from '~icons/lucide/layout-dashboard'
import LucideReceipt from '~icons/lucide/receipt'
import LucideRefreshCw from '~icons/lucide/refresh-cw'
import LucideUserSearch from '~icons/lucide/user-search'
import LucideUsers from '~icons/lucide/users'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const isCollapsed = ref(false)

const titles = {
  Home: 'Home',
  Recruitment: 'Recruitment',
  HumanResource: 'Human Resource',
  EmployeeLifecycle: 'Employee Lifecycle',
  Attendance: 'Attendance',
  ExpenseClaims: 'Expense Claims',
}
const title = computed(() => titles[route.name] || route.name || 'Sapl HR')

const headerMenuItems = computed(() => [
  {
    label: 'Open Desk',
    icon: LucideLayoutDashboard,
    onClick: () => {
      window.location.href = '/app'
    },
  },
  {
    label: 'Logout',
    icon: LucideLogOut,
    onClick: () => authStore.logout(),
  },
])

function item(label, name, icon) {
  return {
    label,
    icon,
    onClick: () => router.push({ name }),
    isActive: route.name === name,
  }
}

const sections = computed(() => [
  {
    label: 'Overview',
    items: [item('Home', 'Home', LucideHome)],
  },
  {
    label: 'Dashboards',
    items: [
      item('Recruitment', 'Recruitment', LucideUserSearch),
      item('Human Resource', 'HumanResource', LucideUsers),
      item('Employee Lifecycle', 'EmployeeLifecycle', LucideRefreshCw),
      item('Attendance', 'Attendance', LucideCalendarCheck),
      item('Expense Claims', 'ExpenseClaims', LucideReceipt),
    ],
  },
])
</script>
