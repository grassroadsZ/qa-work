<template>
  <n-config-provider :theme-overrides="themeOverrides">
    <div class="shell">
      <div v-if="siderOpen" class="scrim" @click="siderOpen = false" />
      <aside class="sider" :class="{ open: siderOpen }">
        <div class="logo">
          <n-icon size="26" color="#5fd3b3"><ShieldCheckmarkOutline /></n-icon>
          <div>
            <div class="logo-name">qa-work</div>
            <div class="logo-sub">对话驱动的测试平台</div>
          </div>
        </div>
        <div class="project-box">
          <div class="project-label">当前项目</div>
          <n-select v-model:value="pid" placeholder="选择项目" :options="projectOptions"
                    @update:value="onProject" />
          <div class="project-actions">
            <n-button size="small" class="sider-btn" @click="showCreate = true">
              <template #icon><n-icon><AddOutline /></n-icon></template>新建项目
            </n-button>
            <n-button size="small" class="sider-btn danger" :disabled="!pid" @click="removeProject">
              <template #icon><n-icon><TrashOutline /></n-icon></template>删除项目
            </n-button>
          </div>
        </div>
        <n-menu inverted :value="activeKey" :options="menuOptions" @update:value="go" />
        <div class="sider-foot">需求 → 功能用例 → 接口用例<br>Git 为唯一事实源</div>
      </aside>
      <div class="main">
        <header class="topbar">
          <n-button quaternary circle class="burger" @click="siderOpen = true">
            <template #icon><n-icon size="22"><MenuOutline /></n-icon></template>
          </n-button>
          <strong>{{ pageTitle }}</strong>
          <span class="muted topbar-project">{{ currentProject?.name || '' }}</span>
        </header>
        <main class="content"><router-view :key="pid" :pid="pid" /></main>
      </div>
    </div>
    <n-modal v-model:show="showCreate" preset="card" title="新建项目"
             style="width:min(480px,94vw)">
      <n-form label-placement="left" label-width="110">
        <n-form-item label="项目名"><n-input v-model:value="form.name" /></n-form-item>
        <n-form-item label="资产仓库路径">
          <n-input v-model:value="form.asset_repo_path" placeholder="/path/to/asset-repo" />
        </n-form-item>
      </n-form>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <n-button @click="showCreate = false">取消</n-button>
          <n-button type="primary" @click="create">创建</n-button>
        </div>
      </template>
    </n-modal>
  </n-config-provider>
</template>

<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NConfigProvider, NSelect, NButton, NMenu, NModal, NForm, NFormItem, NInput, NIcon } from 'naive-ui'
import {
  ShieldCheckmarkOutline, AddOutline, TrashOutline, MenuOutline,
  ChatbubblesOutline, ListOutline, CodeSlashOutline, DocumentTextOutline,
  ServerOutline, LibraryOutline,
} from '@vicons/ionicons5'
import { api } from './api'
import { message, confirm } from './ui'
import { themeOverrides } from './theme'

const route = useRoute(), router = useRouter()
const projects = ref([]), pid = ref(null), showCreate = ref(false), siderOpen = ref(false)
const form = ref({ name: '', asset_repo_path: '' })

const icon = (c) => () => h(NIcon, null, { default: () => h(c) })
const menuOptions = [
  { label: '对话', key: '/chat', icon: icon(ChatbubblesOutline) },
  { label: '功能用例', key: '/functional-cases', icon: icon(ListOutline) },
  { label: '接口用例', key: '/api-cases', icon: icon(CodeSlashOutline) },
  { label: '契约', key: '/contracts', icon: icon(DocumentTextOutline) },
  { label: '环境', key: '/environments', icon: icon(ServerOutline) },
  { label: '知识库', key: '/knowledge', icon: icon(LibraryOutline) },
]
const projectOptions = computed(() => projects.value.map(p => ({ label: p.name, value: p.id })))
const currentProject = computed(() => projects.value.find(p => p.id === pid.value))
const activeKey = computed(() => route.path.startsWith('/reports') ? '/api-cases' : route.path)
const pageTitle = computed(() =>
  menuOptions.find(m => m.key === activeKey.value)?.label || 'qa-work')

function go(key) { siderOpen.value = false; router.push(key) }
async function load() {
  projects.value = await api.projects()
  const saved = Number(localStorage.getItem('pid'))
  pid.value = projects.value.some(p => p.id === saved) ? saved : (projects.value[0]?.id || null)
  if (pid.value) localStorage.setItem('pid', pid.value)
}
async function removeProject() {
  const p = currentProject.value
  try {
    await confirm(
      `删除项目「${p?.name}」？只删平台运行时数据（对话/草案/执行记录），资产仓库 ${p?.asset_repo_path} 保留在磁盘上。`,
      '确认删除')
  } catch { return }
  const r = await api.deleteProject(pid.value)
  message.success(`项目已删除，资产仓库保留：${r.asset_repo_retained}`)
  localStorage.removeItem('pid'); pid.value = null; await load()
}
function onProject(v) { localStorage.setItem('pid', v) }
async function create() {
  const p = await api.createProject(form.value)
  showCreate.value = false; pid.value = p.id; localStorage.setItem('pid', p.id)
  message.success('项目已创建，资产仓库已初始化'); load()
}
onMounted(load)
</script>

<style scoped>
.shell { display: flex; height: 100vh; }
.sider {
  width: 232px; flex: none; display: flex; flex-direction: column; gap: 18px;
  padding: 20px 14px; color: #dcebe5; overflow-y: auto;
  background: linear-gradient(180deg, #0a2a25 0%, #0d3830 55%, #0a2f2a 100%);
}
.logo { display: flex; align-items: center; gap: 10px; padding: 0 6px; }
.logo-name { font-size: 19px; font-weight: 700; letter-spacing: .4px; color: #fff; line-height: 1.1; }
.logo-sub { font-size: 11.5px; color: #8fb8ab; margin-top: 2px; }
.project-box { background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.1);
  border-radius: 12px; padding: 12px; }
.project-label { font-size: 12px; color: #8fb8ab; margin-bottom: 8px; }
.project-actions { display: flex; gap: 8px; margin-top: 10px; }
.project-actions .n-button { flex: 1; min-width: 0; }
.sider-btn { --n-color: rgba(255,255,255,.1); --n-color-hover: rgba(255,255,255,.18);
  --n-color-pressed: rgba(255,255,255,.22); --n-text-color: #dcebe5;
  --n-text-color-hover: #fff; --n-text-color-pressed: #fff;
  --n-border: 1px solid rgba(255,255,255,.16); --n-border-hover: 1px solid rgba(255,255,255,.3);
  --n-padding: 0 6px; font-size: 12.5px; color: #dcebe5; }
.sider-btn.danger { color: #f0a49c; --n-text-color: #f0a49c; --n-text-color-hover: #ffb4ab;
  --n-color: rgba(192,57,43,.16); --n-color-hover: rgba(192,57,43,.28); }
.sider :deep(.n-menu) { --n-item-text-color: #c4ddd4; --n-item-icon-color: #8fb8ab;
  --n-item-text-color-hover: #ffffff; --n-item-icon-color-hover: #ffffff;
  --n-item-color-hover: rgba(255,255,255,.08);
  --n-item-color-active: rgba(95,211,179,.16);
  --n-item-text-color-active: #5fd3b3; --n-item-icon-color-active: #5fd3b3;
  --n-item-height: 42px; }
.sider-foot { margin-top: auto; font-size: 11.5px; line-height: 1.7; color: #6f978a; padding: 0 6px; }
.main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.topbar { display: flex; align-items: center; gap: 10px; padding: 12px 22px;
  background: rgba(255,255,255,.75); border-bottom: 1px solid #d8e2dd; backdrop-filter: blur(6px); }
.topbar strong { font-size: 16px; }
.topbar-project { font-size: 13px; }
.burger { display: none; }
.content { flex: 1; overflow: auto; padding: 20px 22px; }
.scrim { display: none; }
@media (max-width: 820px) {
  .sider { position: fixed; inset: 0 auto 0 0; z-index: 1000;
    transform: translateX(-100%); transition: transform .25s ease;
    box-shadow: 0 0 40px rgba(0,0,0,.35); }
  .sider.open { transform: translateX(0); }
  .scrim { display: block; position: fixed; inset: 0; z-index: 999; background: rgba(10,30,26,.45); }
  .burger { display: inline-flex; }
  .content { padding: 14px; }
  .topbar { padding: 10px 14px; }
}
</style>
