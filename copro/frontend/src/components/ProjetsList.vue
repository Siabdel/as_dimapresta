<template>
  <div class="container py-4">
    <h2>Projets</h2>

    <div v-if="store.error" class="alert alert-danger">{{ store.error }}</div>

    <table class="table table-sm table-bordered align-middle">
      <thead>
        <tr>
          <th>Description</th>
          <th>Type</th>
          <th>Début</th>
          <th>Fin</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!store.loading && !store.error && store.projets.length === 0">
          <td colspan="4" class="text-muted text-center">Aucun projet visible pour votre compte.</td>
        </tr>
        <tr v-for="projet in store.projets" :key="projet.id">
          <td>{{ projet.description }}</td>
          <td>{{ projet.type }}</td>
          <td>{{ projet.date_debut }}</td>
          <td>{{ projet.date_fin ?? '—' }}</td>
        </tr>
      </tbody>
    </table>

    <template v-if="!store.error">
      <hr />
      <h3 class="h5">Nouveau projet</h3>
      <p class="text-muted small">
        Le rattachement à un prestataire se fait pour l'instant depuis l'admin Django
        (pas d'écran dédié — voir TODO.md).
      </p>
      <div v-if="createError" class="alert alert-danger">{{ createError }}</div>
      <form class="row g-2" @submit.prevent="submit">
        <div class="col-md-6">
          <label class="form-label">Description</label>
          <input v-model="form.description" class="form-control" required />
        </div>
        <div class="col-md-3">
          <label class="form-label">Type</label>
          <select v-model="form.type" class="form-select">
            <option value="annuel">Annuel</option>
            <option value="ponctuel">Ponctuel</option>
          </select>
        </div>
        <div class="col-md-3">
          <label class="form-label">Résidence</label>
          <select v-model="form.residence" class="form-select" required>
            <option disabled value="">— choisir —</option>
            <option v-for="r in me.residences" :key="r.id" :value="r.id">{{ r.nom }}</option>
          </select>
        </div>
        <div class="col-md-3">
          <label class="form-label">Date de début</label>
          <input v-model="form.date_debut" type="date" class="form-control" required />
        </div>
        <div class="col-12">
          <button type="submit" class="btn btn-primary" :disabled="submitting">
            {{ submitting ? 'Création…' : 'Créer' }}
          </button>
        </div>
      </form>
    </template>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useProjetStore } from '../stores/projetStore'
import { useMeStore } from '../stores/meStore'

const store = useProjetStore()
const me = useMeStore()

const form = reactive({ description: '', type: 'annuel', residence: '', date_debut: '' })
const submitting = ref(false)
const createError = ref(null)

onMounted(() => {
  store.fetchProjets().catch(() => {})
})

async function submit() {
  submitting.value = true
  createError.value = null
  try {
    await store.createProjet({ ...form })
    form.description = ''
    form.date_debut = ''
  } catch (err) {
    createError.value = err.response?.data
      ? JSON.stringify(err.response.data)
      : 'Échec de la création du projet.'
  } finally {
    submitting.value = false
  }
}
</script>
