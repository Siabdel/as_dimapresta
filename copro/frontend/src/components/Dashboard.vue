<template>
  <div class="container">
    <h2>Tableau de bord</h2>
    <div class="row">
      <div class="col-md-4">
        <div class="card">
          <div class="card-body">
            <h5>Incidents ouverts</h5>
            <p class="display-4">{{ ouvertCount }}</p>
          </div>
        </div>
      </div>
      <!-- autres stats -->
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useIncidentStore } from '../stores/incidentStore'

const store = useIncidentStore()
const ouvertCount = computed(() => store.incidents.filter((i) => i.statut === 'ouvert').length)

onMounted(() => {
  // Erreur déjà capturée dans store.error — .catch() ici évite juste une
  // unhandled promise rejection dans la console.
  store.fetchIncidents().catch(() => {})
})
</script>
