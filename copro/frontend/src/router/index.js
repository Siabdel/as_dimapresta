import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '../components/Dashboard.vue'
import IncidentsList from '../components/IncidentsList.vue'
import ProjetsList from '../components/ProjetsList.vue'
import ActionsList from '../components/ActionsList.vue'

// Pas de garde d'authentification ici : App.vue affiche déjà Login à la place de
// tout ceci tant que authStore.isAuthenticated est faux (voir App.vue). Un routeur
// séparé pour la zone connectée suffit, pas besoin de dupliquer cette logique ici.
export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: Dashboard },
    { path: '/incidents', name: 'incidents', component: IncidentsList },
    { path: '/projets', name: 'projets', component: ProjetsList },
    { path: '/actions', name: 'actions', component: ActionsList },
  ],
})
