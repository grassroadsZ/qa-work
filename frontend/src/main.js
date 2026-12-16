import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Overview from './views/Overview.vue'
import Chat from './views/Chat.vue'
import FunctionalCases from './views/FunctionalCases.vue'
import RequirementPoints from './views/RequirementPoints.vue'
import ApiCases from './views/ApiCases.vue'
import Contracts from './views/Contracts.vue'
import Environments from './views/Environments.vue'
import Report from './views/Report.vue'
import Knowledge from './views/Knowledge.vue'
import Settings from './views/Settings.vue'
import ui from '@nuxt/ui/vue-plugin'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/overview' },
    { path: '/overview', component: Overview },
    { path: '/chat', component: Chat },
    { path: '/requirement-points', component: RequirementPoints },
    { path: '/functional-cases', component: FunctionalCases },
    { path: '/api-cases', component: ApiCases },
    { path: '/contracts', component: Contracts },
    { path: '/environments', component: Environments },
    { path: '/reports/:id', component: Report },
    { path: '/knowledge', component: Knowledge },
    { path: '/settings', component: Settings },
  ],
})
createApp(App).use(router).use(ui).mount('#app')
