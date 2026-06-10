import axios from 'axios'
import WebApp from '@twa-dev/sdk'

const client = axios.create({ baseURL: '/api' })

// Attach Telegram initData as auth header on every request
client.interceptors.request.use((config) => {
  const initData = WebApp.initData
  if (initData) {
    config.headers['X-Telegram-Init-Data'] = initData
  }
  return config
})

export default client
