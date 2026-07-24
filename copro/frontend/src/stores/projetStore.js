import { defineStore } from 'pinia'
import http from '../api/http'

export const useProjetStore = defineStore('projet', {
  state: () => ({
    projets: [],
    loading: false,
    error: null,
  }),
  actions: {
    async fetchProjets() {
      this.loading = true
      this.error = null
      try {
        const res = await http.get('/api/projets/')
        this.projets = res.data
      } catch (err) {
        this.error = "Impossible de charger les projets."
        throw err
      } finally {
        this.loading = false
      }
    },
    async createProjet(data) {
      const res = await http.post('/api/projets/', data)
      this.projets.push(res.data)
      return res.data
    },
  },
})
