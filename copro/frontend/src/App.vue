<template>
  <div v-if="!auth.isAuthenticated" class="d-flex justify-content-center align-items-center vh-100">
    <Login />
  </div>
  <div v-else>
    <div class="d-flex justify-content-end align-items-center p-2 border-bottom">
      <button class="btn btn-sm btn-outline-secondary" @click="auth.logout()">Déconnexion</button>
    </div>
    <Dashboard />
  </div>
</template>

<script setup>
import Dashboard from './components/Dashboard.vue'
import Login from './components/Login.vue'
import { useAuthStore } from './stores/authStore'

const auth = useAuthStore()
</script>
