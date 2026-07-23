import { defineStore } from 'pinia'
import axios from 'axios'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    access: localStorage.getItem('access_token') || null,
    refresh: localStorage.getItem('refresh_token') || null,
    error: null,
  }),
  getters: {
    isAuthenticated: (state) => !!state.access,
  },
  actions: {
    async login(username, password) {
      this.error = null
      try {
        // axios brut (pas l'instance http.js) : un login ne doit jamais porter
        // l'Authorization d'un ancien token expiré.
        const res = await axios.post('/api/token/', { username, password })
        this.setTokens(res.data.access, res.data.refresh)
      } catch (err) {
        this.error = 'Identifiant ou mot de passe incorrect.'
        throw err
      }
    },
    async refreshAccessToken() {
      if (!this.refresh) {
        throw new Error('Pas de refresh token disponible.')
      }
      // axios brut ici aussi : si ce POST passait par http.js, un 401 sur le
      // refresh lui-même redéclencherait l'intercepteur de refresh -> boucle infinie.
      const res = await axios.post('/api/token/refresh/', { refresh: this.refresh })
      this.setTokens(res.data.access, this.refresh)
      return res.data.access
    },
    setTokens(access, refresh) {
      this.access = access
      this.refresh = refresh
      localStorage.setItem('access_token', access)
      localStorage.setItem('refresh_token', refresh)
    },
    logout() {
      this.access = null
      this.refresh = null
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
    },
  },
})
