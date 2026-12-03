import { call, createResource } from 'frappe-ui'
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

const LOGIN_PAGE = '/login'
const URI_USER_INFO = 'sapl.api.auth.get_user'

export const useAuthStore = defineStore('auth', () => {
  const userInfo = createResource({
    url: URI_USER_INFO,
  })

  const init = async () => {
    if (userInfo.fetched) return
    await userInfo.fetch()
  }

  const user__ = computed(() => userInfo.data || {})
  const hasDeskAccess = computed(() => !!user__.value.has_desk_access)
  const userId = computed(() => user__.value.user_id)
  const userName = computed(() => user__.value.user_name)
  const userImage = computed(() => user__.value.user_image)

  function sessionUser() {
    const cookies = new URLSearchParams(document.cookie.split('; ').join('&'))
    let _sessionUser = cookies.get('user_id')
    if (_sessionUser === 'Guest') {
      _sessionUser = null
    }
    return _sessionUser
  }

  const user = ref(sessionUser())
  const isLoggedIn = computed(() => !!user.value)

  function logout() {
    user.value = null
    call('logout').then(() => {
      window.location.href = LOGIN_PAGE
    })
  }

  return {
    init,
    hasDeskAccess,
    isLoggedIn,
    userId,
    userName,
    userImage,
    user,
    logout,
    reloadUser: userInfo.reload,
  }
})
