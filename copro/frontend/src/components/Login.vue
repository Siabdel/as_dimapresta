<template>
  <div class="card p-4 shadow-sm" style="min-width: 320px;">
    <h1 class="h4 mb-3">Connexion</h1>
    <form @submit.prevent="submit">
      <div class="mb-3">
        <label class="form-label" for="username">Identifiant</label>
        <input
          id="username"
          v-model="username"
          class="form-control"
          autocomplete="username"
          required
        />
      </div>
      <div class="mb-3">
        <label class="form-label" for="password">Mot de passe</label>
        <input
          id="password"
          v-model="password"
          type="password"
          class="form-control"
          autocomplete="current-password"
          required
        />
      </div>
      <div v-if="auth.error" class="alert alert-danger py-2">{{ auth.error }}</div>
      <button type="submit" class="btn btn-primary w-100" :disabled="submitting">
        {{ submitting ? 'Connexion…' : 'Se connecter' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useAuthStore } from '../stores/authStore'

const auth = useAuthStore()
const username = ref('')
const password = ref('')
const submitting = ref(false)

async function submit() {
  submitting.value = true
  try {
    await auth.login(username.value, password.value)
  } catch {
    // auth.error déjà renseigné par le store, rien à faire de plus ici.
  } finally {
    submitting.value = false
  }
}
</script>
