<template>
  <div class="container py-4">
    <h2>Incidents</h2>

    <div v-if="store.error" class="alert alert-danger">{{ store.error }}</div>

    <table class="table table-sm table-bordered align-middle">
      <thead>
        <tr>
          <th>Titre</th>
          <th>Priorité</th>
          <th>Statut</th>
          <th>Projet</th>
          <th>Créé le</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!store.loading && store.incidents.length === 0">
          <td colspan="5" class="text-muted text-center">Aucun incident visible pour votre compte.</td>
        </tr>
        <tr v-for="incident in store.incidents" :key="incident.id">
          <td>{{ incident.titre }}</td>
          <td><span :class="prioriteBadge(incident.priorite)">{{ incident.priorite }}</span></td>
          <td>{{ incident.statut }}</td>
          <td>{{ incident.projet ?? '—' }}</td>
          <td>{{ formatDate(incident.date_creation) }}</td>
        </tr>
      </tbody>
    </table>

    <hr />

    <h3 class="h5">Nouvel incident</h3>
    <div v-if="createError" class="alert alert-danger">{{ createError }}</div>
    <form class="row g-2" @submit.prevent="submit">
      <div class="col-md-6">
        <label class="form-label">Titre</label>
        <input v-model="form.titre" class="form-control" required />
      </div>
      <div class="col-md-3">
        <label class="form-label">Priorité</label>
        <select v-model="form.priorite" class="form-select">
          <option value="basse">Basse</option>
          <option value="moyenne">Moyenne</option>
          <option value="haute">Haute</option>
          <option value="critique">Critique</option>
        </select>
      </div>

      <div v-if="me.isPrestataire" class="col-md-3">
        <label class="form-label">Projet</label>
        <select v-model="form.projet" class="form-select" required>
          <option disabled value="">— choisir —</option>
          <option v-for="p in me.prestataire.projets" :key="p.id" :value="p.id">{{ p.description }}</option>
        </select>
      </div>
      <div v-else class="col-md-3">
        <label class="form-label">Résidence</label>
        <select v-model="form.residence" class="form-select" required>
          <option disabled value="">— choisir —</option>
          <option v-for="r in me.residences" :key="r.id" :value="r.id">{{ r.nom }}</option>
        </select>
      </div>

      <div class="col-12">
        <label class="form-label">Description</label>
        <textarea v-model="form.description" class="form-control" rows="2" required></textarea>
      </div>

      <div class="col-12">
        <button type="submit" class="btn btn-primary" :disabled="submitting">
          {{ submitting ? 'Création…' : 'Créer' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useIncidentStore } from '../stores/incidentStore'
import { useMeStore } from '../stores/meStore'

const store = useIncidentStore()
const me = useMeStore()

const form = reactive({ titre: '', description: '', priorite: 'moyenne', residence: '', projet: '' })
const submitting = ref(false)
const createError = ref(null)

onMounted(() => {
  store.fetchIncidents().catch(() => {})
})

function prioriteBadge(priorite) {
  const map = { basse: 'badge text-bg-secondary', moyenne: 'badge text-bg-info',
    haute: 'badge text-bg-warning', critique: 'badge text-bg-danger' }
  return map[priorite] ?? 'badge text-bg-secondary'
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString('fr-FR')
}

async function submit() {
  submitting.value = true
  createError.value = null
  try {
    const payload = { titre: form.titre, description: form.description, priorite: form.priorite }
    if (me.isPrestataire) {
      payload.projet = form.projet
    } else {
      payload.residence = form.residence
    }
    await store.createIncident(payload)
    form.titre = ''
    form.description = ''
    form.priorite = 'moyenne'
  } catch (err) {
    createError.value = err.response?.data
      ? JSON.stringify(err.response.data)
      : "Échec de la création de l'incident."
  } finally {
    submitting.value = false
  }
}
</script>
