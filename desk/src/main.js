import { createApp } from 'vue'
import {
  Button,
  Dialog,
  ErrorMessage,
  FormControl,
  frappeRequest,
  FrappeUI,
  setConfig,
  TextInput,
  Toast,
} from 'frappe-ui'
import { createPinia } from 'pinia'
import App from './App.vue'
import './index.css'
import { router } from './router'
import { initSocket } from './socket'

const globalComponents = {
  Button,
  Dialog,
  ErrorMessage,
  FormControl,
  TextInput,
  Toast,
}

setConfig('resourceFetcher', frappeRequest)

const pinia = createPinia()
const app = createApp(App)

app.use(FrappeUI)
app.use(pinia)
app.use(router)

for (const c in globalComponents) {
  app.component(c, globalComponents[c])
}

function mountApp() {
  const socket = initSocket()
  app.config.globalProperties.$socket = socket
  app.mount('#app')
}

if (import.meta.env.DEV) {
  frappeRequest({
    url: '/api/method/sapl.www.sapl_hr.index.get_context_for_dev',
  }).then((values) => {
    for (const key in values) {
      window[key] = values[key]
    }
    mountApp()
  })
} else {
  mountApp()
}
