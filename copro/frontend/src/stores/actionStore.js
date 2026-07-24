import { defineStore } from 'pinia'
import http from '../api/http'

export const useActionStore = defineStore('action', {
  state: () => ({
    actions: [],
    loading: false,
    error: null,
  }),
  actions: {
    async fetchActions() {
      this.loading = true
      this.error = null
      try {
        const res = await http.get('/api/actions/')
        this.actions = res.data
      } catch (err) {
        this.error = "Impossible de charger les actions."
        throw err
      } finally {
        this.loading = false
      }
    },
    async createAction(data) {
      const res = await http.post('/api/actions/', data)
      this.actions.push(res.data)
      return res.data
    },
    // Seul moyen de faire passer validation_CS (PATCH générique réservé à
    // Gestionnaire/Syndic — voir ActionViewSet.get_permissions).
    async validerAction(id) {
      const res = await http.patch(`/api/actions/${id}/valider/`, { validation_CS: true })
      const index = this.actions.findIndex((a) => a.id === id)
      if (index !== -1) this.actions[index] = res.data
      return res.data
    },
  },
})
