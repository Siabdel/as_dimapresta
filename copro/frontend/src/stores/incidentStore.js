
import { defineStore } from 'pinia'
import axios from 'axios'

export const useIncidentStore = defineStore('incident', {
  state: () => ({
    incidents: [],
    loading: false,
  }),
  actions: {
    async fetchIncidents() {
      this.loading = true
      const res = await axios.get('/api/incidents/')
      this.incidents = res.data
      this.loading = false
    },
    async createIncident(data) {
      const res = await axios.post('/api/incidents/', data)
      this.incidents.push(res.data)
      return res.data
    },
  },
})