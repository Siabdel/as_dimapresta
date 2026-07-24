<template>
  <div v-if="!auth.isAuthenticated" class="d-flex justify-content-center align-items-center vh-100">
    <Login />
  </div>
  <div v-else>
    <Navbar />
    <router-view />
  </div>
</template>

<script setup>
import { watch } from 'vue'
import Login from './components/Login.vue'
import Navbar from './components/Navbar.vue'
import { useAuthStore } from './stores/authStore'
import { useMeStore } from './stores/meStore'

const auth = useAuthStore()
const me = useMeStore()

// Récupère le profil (rôles/résidences/prestataire) dès la connexion — y compris au
// premier chargement si un token valide était déjà en localStorage (rechargement de page).
watch(
  () => auth.isAuthenticated,
  (isAuth) => {
    if (isAuth) me.fetchMe()
  },
  { immediate: true },
)
</script>
