
import { defineStore } from 'pinia'
import http from '../api/http'

export const useIncidentStore = defineStore('incident', {
  state: () => ({
    incidents: [],
    loading: false,
    error: null,
  }),
  actions: {
    async fetchIncidents() {
      this.loading = true
      this.error = null
      try {
        const res = await http.get('/api/incidents/')
        this.incidents = res.data
      } catch (err) {
        this.error = "Impossible de charger les incidents."
        throw err
      } finally {
        this.loading = false
      }
    },
    async createIncident(data) {
      const res = await http.post('/api/incidents/', data)
      this.incidents.push(res.data)
      return res.data
    },
  },
})