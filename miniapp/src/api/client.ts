import axios from 'axios'
import { getInitData } from '../tg'

const client = axios.create({ baseURL: '/api' })

client.interceptors.request.use((config) => {
  const initData = getInitData()
  if (initData) {
    config.headers['X-Telegram-Init-Data'] = initData
  }
  return config
})

export default client
