<template>
  <div class="container py-4">
    <h2>Actions</h2>

    <div v-if="store.error" class="alert alert-danger">{{ store.error }}</div>

    <table class="table table-sm table-bordered align-middle">
      <thead>
        <tr>
          <th>Description</th>
          <th>Échéance</th>
          <th>Statut</th>
          <th>Validée CS</th>
          <th v-if="me.canValiderAction"></th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!store.loading && store.actions.length === 0">
          <td :colspan="me.canValiderAction ? 5 : 4" class="text-muted text-center">
            Aucune action visible pour votre compte.
          </td>
        </tr>
        <tr v-for="action in store.actions" :key="action.id">
          <td>{{ action.description }}</td>
          <td>{{ action.echeance }}</td>
          <td>{{ action.statut }}</td>
          <td>
            <span :class="action.validation_CS ? 'badge text-bg-success' : 'badge text-bg-secondary'">
              {{ action.validation_CS ? 'Oui' : 'Non' }}
            </span>
          </td>
          <td v-if="me.canValiderAction">
            <button
              v-if="!action.validation_CS"
              class="btn btn-sm btn-outline-success"
              :disabled="validatingId === action.id"
              @click="valider(action.id)"
            >
              Valider
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <hr />

    <h3 class="h5">Nouvelle action</h3>
    <div v-if="createError" class="alert alert-danger">{{ createError }}</div>
    <p class="text-muted small">Assignée automatiquement à votre compte ({{ me.username }}).</p>
    <form class="row g-2" @submit.prevent="submit">
      <div class="col-md-6">
        <label class="form-label">Description</label>
        <input v-model="form.description" class="form-control" required />
      </div>
      <div class="col-md-3">
        <label class="form-label">Échéance</label>
        <input v-model="form.echeance" type="date" class="form-control" required />
      </div>
      <div class="col-md-3">
        <label class="form-label">Rattacher à</label>
        <select v-model="linkType" class="form-select">
          <option value="incident">Un incident</option>
          <option v-if="me.canSeeProjets" value="projet">Un projet</option>
        </select>
      </div>

      <div v-if="linkType === 'incident'" class="col-12">
        <label class="form-label">Incident</label>
        <select v-model="form.incident" class="form-select" required>
          <option disabled value="">— choisir —</option>
          <option v-for="i in incidentStore.incidents" :key="i.id" :value="i.id">{{ i.titre }}</option>
        </select>
      </div>
      <div v-else class="col-12">
        <label class="form-label">Projet</label>
        <select v-model="form.projet" class="form-select" required>
          <option disabled value="">— choisir —</option>
          <option v-for="p in projetStore.projets" :key="p.id" :value="p.id">{{ p.description }}</option>
        </select>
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
import { useActionStore } from '../stores/actionStore'
import { useIncidentStore } from '../stores/incidentStore'
import { useProjetStore } from '../stores/projetStore'
import { useMeStore } from '../stores/meStore'

const store = useActionStore()
const incidentStore = useIncidentStore()
const projetStore = useProjetStore()
const me = useMeStore()

const linkType = ref('incident')
const form = reactive({ description: '', echeance: '', incident: '', projet: '' })
const submitting = ref(false)
const createError = ref(null)
const validatingId = ref(null)

onMounted(() => {
  store.fetchActions().catch(() => {})
  incidentStore.fetchIncidents().catch(() => {})
  if (me.canSeeProjets) projetStore.fetchProjets().catch(() => {})
})

async function submit() {
  submitting.value = true
  createError.value = null
  try {
    const payload = {
      description: form.description,
      echeance: form.echeance,
      responsable: me.id,
    }
    if (linkType.value === 'incident') {
      payload.incident = form.incident
    } else {
      payload.projet = form.projet
    }
    await store.createAction(payload)
    form.description = ''
    form.echeance = ''
    form.incident = ''
    form.projet = ''
  } catch (err) {
    createError.value = err.response?.data
      ? JSON.stringify(err.response.data)
      : 'Échec de la création de l\'action.'
  } finally {
    submitting.value = false
  }
}

async function valider(id) {
  validatingId.value = id
  try {
    await store.validerAction(id)
  } catch {
    store.error = "Échec de la validation."
  } finally {
    validatingId.value = null
  }
}
</script>
