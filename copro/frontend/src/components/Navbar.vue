<template>
  <nav class="navbar navbar-expand navbar-light bg-light border-bottom px-3">
    <span class="navbar-brand mb-0 h1 fs-6">Suivi copropriété</span>
    <div class="navbar-nav me-auto">
      <router-link class="nav-link" to="/">Tableau de bord</router-link>
      <router-link class="nav-link" to="/incidents">Incidents</router-link>
      <router-link v-if="me.canSeeProjets" class="nav-link" to="/projets">Projets</router-link>
      <router-link class="nav-link" to="/actions">Actions</router-link>
    </div>
    <span v-if="me.username" class="text-muted small me-3">{{ me.username }}</span>
    <button class="btn btn-sm btn-outline-secondary" @click="logout">Déconnexion</button>
  </nav>
</template>

<script setup>
import { useAuthStore } from '../stores/authStore'
import { useMeStore } from '../stores/meStore'

const auth = useAuthStore()
const me = useMeStore()

function logout() {
  me.reset()
  auth.logout()
}
</script>
