import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import Chat from './views/Chat.vue'
import FunctionalCases from './views/FunctionalCases.vue'
import ApiCases from './views/ApiCases.vue'
import Contracts from './views/Contracts.vue'
import Environments from './views/Environments.vue'
import Report from './views/Report.vue'
import Knowledge from './views/Knowledge.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/chat' },
    { path: '/chat', component: Chat },
    { path: '/functional-cases', component: FunctionalCases },
    { path: '/api-cases', component: ApiCases },
    { path: '/contracts', component: Contracts },
    { path: '/environments', component: Environments },
    { path: '/reports/:id', component: Report },
    { path: '/knowledge', component: Knowledge },
  ],
})
createApp(App).use(router).use(ElementPlus).mount('#app')
