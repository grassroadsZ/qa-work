<template>
  <UApp :locale="zh_cn" :toaster="{ position: 'top-center', expand: true }">
    <div class="flex min-h-screen">
      <!-- 左侧菜单栏（桌面固定） -->
      <aside class="sticky top-0 hidden h-screen w-60 shrink-0 lg:block">
        <AppSidebar :pid="pid" :project-options="projectOptions" :nav-items="navItems" :ai-mode="aiMode"
                    :asset-path="currentProject?.asset_repo_path || ''"
                    @update:pid="onProject" @create="showCreate = true" @edit="openEdit" @remove="removeProject" />
      </aside>

      <!-- 左侧菜单栏（移动抽屉） -->
      <USlideover v-model:open="drawerOpen" side="left" :ui="{ overlay: 'z-[60]', content: 'z-[60] w-72 max-w-[85vw]' }">
        <template #content>
          <AppSidebar :pid="pid" :project-options="projectOptions" :nav-items="navItems" :ai-mode="aiMode"
                      :asset-path="currentProject?.asset_repo_path || ''"
                      @update:pid="onProject" @create="drawerOpen = false; showCreate = true"
                      @edit="drawerOpen = false; openEdit()"
                      @remove="drawerOpen = false; removeProject()" @navigate="drawerOpen = false" />
        </template>
      </USlideover>

      <!-- 右侧内容区 -->
      <div class="flex min-w-0 flex-1 flex-col">
        <header class="sticky top-0 z-40 flex items-end gap-4 border-b border-[#d9d9df] bg-[#f5f5f7]/90 px-4 pb-4 pt-6 backdrop-blur-md sm:px-8">
          <UButton color="neutral" variant="ghost" icon="i-lucide-menu" class="mb-1 lg:hidden"
                   aria-label="打开菜单" @click="drawerOpen = true" />
          <div class="min-w-0">
            <h1 class="truncate text-[28px] font-semibold leading-tight tracking-[-0.03em] text-[#111111]">{{ pageTitle }}</h1>
            <p v-if="currentProject" class="mt-0.5 truncate text-[13px] text-[#515156]">{{ currentProject.name }}</p>
          </div>
          <span class="flex-1" />
          <span v-if="aiMode === 'mock'" class="mb-1 shrink-0 whitespace-nowrap text-xs text-[#8f4c04]"
                title="未配置 Magpie 网关，本地规则生成器替身">本地规则模型</span>
        </header>

        <main class="mx-auto w-full max-w-[1280px] flex-1 px-4 py-8 sm:px-8">
          <div v-if="!projectsLoaded && !pid" aria-busy="true" aria-label="正在加载项目">
            <USkeleton class="h-10 w-64 max-w-full" />
            <USkeleton class="mt-6 h-40 w-full rounded-2xl" />
            <USkeleton class="mt-4 h-40 w-full rounded-2xl" />
          </div>
          <RouterView v-else v-slot="{ Component }">
            <Transition name="page" mode="out-in">
              <component :is="Component" :key="`${pid}-${$route.path}`" :pid="pid"
                         @update:pid="onProject" />
            </Transition>
          </RouterView>
        </main>

        <footer class="px-8 py-6 text-center text-xs text-[#5c5c61]">
          需求 → 需求评审 → 需求点 → 功能用例 → 接口用例 · Git 为唯一事实源
        </footer>
      </div>
    </div>

    <UModal v-model:open="showCreate" title="新建项目" :ui="{ content: 'w-[min(448px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-4">
          <UFormField label="项目名" required><UInput v-model="form.name" class="w-full" placeholder="如：交易大赛 V1.1" @keyup.enter="create" /></UFormField>
          <UFormField label="资产仓库路径（可选）"
                      help="存需求/功能用例/接口用例/接口库/知识库的 Git 仓库。留空自动创建到 平台 data/projects/项目名/；填相对路径按你的主目录解析。">
            <UInput v-model="form.asset_repo_path" placeholder="留空自动创建到 平台 data/projects/项目名/" class="w-full" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" :disabled="savingProject" @click="showCreate = false">取消</UButton>
          <UButton color="primary" :loading="savingProject" :disabled="!form.name.trim()" @click="create">创建</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showEdit" title="编辑项目" :ui="{ content: 'w-[min(448px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-4">
          <UFormField label="项目名" required><UInput v-model="editForm.name" class="w-full" @keyup.enter="saveEdit" /></UFormField>
          <UFormField label="资产仓库路径" required
                      help="改路径会在新目录初始化资产结构，旧目录保留不动（资产不会自动迁移）。相对路径按你的主目录解析。">
            <UInput v-model="editForm.asset_repo_path" class="w-full" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" :disabled="savingProject" @click="showEdit = false">取消</UButton>
          <UButton color="primary" :loading="savingProject" :disabled="!editForm.name.trim()" @click="saveEdit">保存</UButton>
        </div>
      </template>
    </UModal>

    <UModal :open="confirmState.open" :title="confirmState.title" :ui="{ content: 'w-[min(448px,calc(100vw-32px))] max-w-none' }"
            @update:open="(v) => { if (!v) settleConfirm(false) }">
      <template #body><p class="text-sm leading-relaxed">{{ confirmState.content }}</p></template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="settleConfirm(false)">取消</UButton>
          <UButton color="warning" @click="settleConfirm(true)">确定</UButton>
        </div>
      </template>
    </UModal>
  </UApp>
</template>

<script setup>
import { zh_cn } from '@nuxt/ui/locale'
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { message, confirm, confirmState, settleConfirm, errText } from './ui'
import AppSidebar from './components/AppSidebar.vue'

const route = useRoute()
const projects = ref([]), showCreate = ref(false), showEdit = ref(false), aiMode = ref(''), drawerOpen = ref(false)
const projectsLoaded = ref(false), savingProject = ref(false)
// 首帧同步恢复上次选中项目，刷新/切换不再闪「请先选择项目」；列表回来后校验有效性
const pid = ref(Number(localStorage.getItem('pid')) || null)
const form = ref({ name: '', asset_repo_path: '' })
const editForm = ref({ name: '', asset_repo_path: '' })

const NAV = [
  { label: '项目概览', icon: 'i-lucide-layout-dashboard', to: '/overview' },
  { label: '对话', icon: 'i-lucide-messages-square', to: '/chat' },
  { label: '需求点', icon: 'i-lucide-git-branch', to: '/requirement-points' },
  { label: '功能用例', icon: 'i-lucide-list-checks', to: '/functional-cases' },
  { label: '接口用例', icon: 'i-lucide-code-xml', to: '/api-cases' },
  { label: '接口库', icon: 'i-lucide-database', to: '/contracts' },
  { label: '环境', icon: 'i-lucide-server', to: '/environments' },
  { label: '知识库', icon: 'i-lucide-library', to: '/knowledge' },
  { label: '设置', icon: 'i-lucide-settings', to: '/settings' },
]
const isActive = (to) => route.path === to || (to === '/api-cases' && route.path.startsWith('/reports'))
const navItems = computed(() => NAV.map(n => ({
  ...n, active: isActive(n.to), onSelect: () => { drawerOpen.value = false },
})))
const pageTitle = computed(() => NAV.find(n => isActive(n.to))?.label || 'qa-work')
const projectOptions = computed(() => projects.value.map(p => ({ label: p.name, value: p.id })))
const currentProject = computed(() => projects.value.find(p => p.id === pid.value))

async function load() {
  try {
    projects.value = await api.projects()
    // 选中项目持久化：localStorage 恢复的 pid 仍有效就保持（不闪空态、不跳项目）；
    // 无保存/已删除时默认进最近有活动的项目。
    const saved = Number(localStorage.getItem('pid'))
    const recent = [...projects.value].sort((a, b) =>
      String(b.last_activity_at || '').localeCompare(String(a.last_activity_at || '')))[0]
    pid.value = projects.value.some(p => p.id === saved) ? saved : (recent?.id || null)
    if (pid.value) { localStorage.setItem('pid', pid.value); localStorage.setItem('pid_explicit', '1') }
    aiMode.value = (await api.health()).ai_mode
  } finally { projectsLoaded.value = true }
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
  localStorage.removeItem('pid'); localStorage.removeItem('pid_explicit')
  pid.value = null; await load()
}
function onProject(v) {
  pid.value = v
  localStorage.setItem('pid', v); localStorage.setItem('pid_explicit', '1')
}
async function create() {
  if (savingProject.value) return
  const name = form.value.name.trim()
  if (!name) { message.warning('请填写项目名'); return }
  savingProject.value = true
  try {
    const p = await api.createProject({ name, asset_repo_path: form.value.asset_repo_path.trim() })
    showCreate.value = false; pid.value = p.id
    localStorage.setItem('pid', p.id); localStorage.setItem('pid_explicit', '1')
    form.value = { name: '', asset_repo_path: '' }
    message.success(`项目已创建，资产仓库：${p.asset_repo_path}`); load()
  } catch (e) { message.error(errText(e)) }
  finally { savingProject.value = false }
}
function openEdit() {
  const p = currentProject.value
  if (!p) return
  editForm.value = { name: p.name, asset_repo_path: p.asset_repo_path }
  showEdit.value = true
}
async function saveEdit() {
  if (savingProject.value) return
  const name = editForm.value.name.trim()
  if (!name) { message.warning('请填写项目名'); return }
  savingProject.value = true
  try {
    const p = await api.updateProject(pid.value, { name, asset_repo_path: editForm.value.asset_repo_path.trim() })
    showEdit.value = false
    message.success(`项目已更新，资产仓库：${p.asset_repo_path}`); load()
  } catch (e) { message.error(errText(e)) }
  finally { savingProject.value = false }
}
onMounted(load)
// 设置页改完配置切页时刷新 mock/real 徽标
watch(() => route.path, async () => { try { aiMode.value = (await api.health()).ai_mode } catch { /* 静默忽略短暂网络波动 */ } })
</script>
