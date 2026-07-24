import { defineStore } from 'pinia'
import http from '../api/http'

export const useMeStore = defineStore('me', {
  state: () => ({
    id: null,
    username: null,
    roles: [],
    residences: [],
    prestataire: null,
    loaded: false,
  }),
  getters: {
    // Gestionnaire/Syndic seuls : ProjetViewSet/ReleveViewSet sont IsGestionnaireOrSyndic
    // exclusif (voir copro/permissions.py) — CS et Prestataire y sont en 403 même en GET.
    canSeeProjets: (state) => state.roles.some((r) => ['Gestionnaire', 'Syndic'].includes(r)),
    canValiderAction: (state) => state.roles.some((r) => ['CS', 'Gestionnaire', 'Syndic'].includes(r)),
    isPrestataire: (state) => state.prestataire !== null,
  },
  actions: {
    async fetchMe() {
      const res = await http.get('/api/me/')
      this.id = res.data.id
      this.username = res.data.username
      this.roles = res.data.roles
      this.residences = res.data.residences
      this.prestataire = res.data.prestataire
      this.loaded = true
    },
    reset() {
      this.id = null
      this.username = null
      this.roles = []
      this.residences = []
      this.prestataire = null
      this.loaded = false
    },
  },
})
