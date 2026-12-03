import { useAuthStore } from '@/stores/auth'
import { createRouter, createWebHistory } from 'vue-router'

export const LOGIN_PAGE = '/login'

const routes = [
  {
    path: '/',
    component: () => import('@/roots/DeskRoot.vue'),
    children: [
      { path: '', redirect: '/home' },
      {
        path: 'home',
        name: 'Home',
        component: () => import('@/pages/Home.vue'),
      },
      {
        path: 'recruitment',
        name: 'Recruitment',
        component: () => import('@/pages/dashboards/Recruitment.vue'),
      },
      {
        path: 'human-resource',
        name: 'HumanResource',
        component: () => import('@/pages/dashboards/HumanResource.vue'),
      },
      {
        path: 'employee-lifecycle',
        name: 'EmployeeLifecycle',
        component: () => import('@/pages/dashboards/EmployeeLifecycle.vue'),
      },
      {
        path: 'attendance',
        name: 'Attendance',
        component: () => import('@/pages/dashboards/Attendance.vue'),
      },
      {
        path: 'expense-claims',
        name: 'ExpenseClaims',
        component: () => import('@/pages/dashboards/ExpenseClaims.vue'),
      },
    ],
  },
]

export const router = createRouter({
  history: createWebHistory('/sapl_hr/'),
  routes,
})

router.beforeEach(async (to, _, next) => {
  const authStore = useAuthStore()

  if (authStore.isLoggedIn) {
    try {
      await authStore.init()
    } catch (e) {
      // Session expired / invalid (e.g. stale user_id cookie) — fall back to login
      authStore.user = null
    }
  }

  if (!authStore.isLoggedIn) {
    const redirectURL = to.fullPath !== '/' ? to.fullPath : ''
    window.location.href =
      LOGIN_PAGE +
      (redirectURL ? `?redirect-to=/sapl_hr${redirectURL}` : '/sapl_hr')
  } else {
    next()
  }
})
