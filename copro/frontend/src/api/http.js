import axios from 'axios'
import { useAuthStore } from '../stores/authStore'

// Instance dédiée aux appels API protégés : porte le token JWT et gère le
// refresh automatique sur 401. Login/refresh eux-mêmes passent par axios brut
// (voir authStore.js) pour ne pas boucler sur cet intercepteur.
const http = axios.create()

http.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.access) {
    config.headers.Authorization = `Bearer ${auth.access}`
  }
  return config
})

let refreshingPromise = null

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    const auth = useAuthStore()
    const original = error.config

    if (error.response?.status === 401 && auth.refresh && !original._retry) {
      original._retry = true
      try {
        refreshingPromise = refreshingPromise || auth.refreshAccessToken()
        const access = await refreshingPromise
        refreshingPromise = null
        original.headers.Authorization = `Bearer ${access}`
        return http(original)
      } catch (refreshError) {
        refreshingPromise = null
        auth.logout()
        return Promise.reject(refreshError)
      }
    }
    return Promise.reject(error)
  }
)

export default http
