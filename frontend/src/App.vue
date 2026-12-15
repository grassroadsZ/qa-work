<template>
  <UApp>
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
                      @remove="removeProject" @navigate="drawerOpen = false" />
        </template>
      </USlideover>

      <!-- 右侧内容区 -->
      <div class="flex min-w-0 flex-1 flex-col">
        <header class="sticky top-0 z-40 flex h-14 items-center gap-3 border-b border-[#d8e2dd] bg-white/85 px-4 backdrop-blur-md sm:px-6">
          <UButton color="neutral" variant="ghost" icon="i-lucide-menu" class="lg:hidden"
                   aria-label="打开菜单" @click="drawerOpen = true" />
          <span class="flex items-center gap-2 lg:hidden">
            <span class="grid size-7 place-items-center rounded-lg bg-gradient-to-br from-[#12836f] to-[#0a5749]">
              <UIcon name="i-lucide-shield-check" class="size-4 text-[#5fd3b3]" />
            </span>
            <strong class="text-[15px]">qa-work</strong>
          </span>
          <h1 class="hidden text-[15px] font-semibold text-[#1c2b27] lg:block">{{ pageTitle }}</h1>
          <span v-if="currentProject" class="hidden text-xs text-[#7a8d86] md:block">{{ currentProject.name }}</span>
          <span class="flex-1" />
          <UBadge v-if="aiMode === 'mock'" color="warning" variant="subtle" class="shrink-0 whitespace-nowrap"
                  title="未配置 Magpie 网关，本地规则生成器替身">
            mock 模型
          </UBadge>
        </header>

        <main class="mx-auto w-full max-w-[1600px] flex-1 px-4 py-5 sm:px-6">
          <RouterView v-slot="{ Component }">
            <Transition name="page" mode="out-in">
              <component :is="Component" :key="`${pid}-${$route.path}`" :pid="pid" />
            </Transition>
          </RouterView>
        </main>

        <footer class="border-t border-[#d8e2dd] px-6 py-3 text-center text-xs text-[#7a8d86]">
          需求 → 需求评审 → 需求点 → 功能用例 → 接口用例 · Git 为唯一事实源
        </footer>
      </div>
    </div>

    <UModal v-model:open="showCreate" title="新建项目" :ui="{ content: 'max-w-md' }">
      <template #body>
        <div class="flex flex-col gap-4">
          <UFormField label="项目名"><UInput v-model="form.name" class="w-full" /></UFormField>
          <UFormField label="资产仓库路径（可选）"
                      help="存需求/功能用例/接口用例/契约/知识库的 Git 仓库。留空自动创建到平台 data/assets/项目名/；填相对路径按你的主目录解析。">
            <UInput v-model="form.asset_repo_path" placeholder="留空自动创建，或填 ~/qa-assets/项目名" class="w-full" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showCreate = false">取消</UButton>
          <UButton color="primary" @click="create">创建</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showEdit" title="编辑项目" :ui="{ content: 'max-w-md' }">
      <template #body>
        <div class="flex flex-col gap-4">
          <UFormField label="项目名"><UInput v-model="editForm.name" class="w-full" /></UFormField>
          <UFormField label="资产仓库路径"
                      help="改路径会在新目录初始化资产结构，旧目录保留不动（资产不会自动迁移）。相对路径按你的主目录解析。">
            <UInput v-model="editForm.asset_repo_path" class="w-full" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showEdit = false">取消</UButton>
          <UButton color="primary" @click="saveEdit">保存</UButton>
        </div>
      </template>
    </UModal>

    <UModal :open="confirmState.open" :title="confirmState.title" :ui="{ content: 'max-w-md' }"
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
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { message, confirm, confirmState, settleConfirm, errText } from './ui'
import AppSidebar from './components/AppSidebar.vue'

const route = useRoute()
const projects = ref([]), pid = ref(null), showCreate = ref(false), showEdit = ref(false), aiMode = ref(''), drawerOpen = ref(false)
const form = ref({ name: '', asset_repo_path: '' })
const editForm = ref({ name: '', asset_repo_path: '' })

const NAV = [
  { label: '对话', icon: 'i-lucide-messages-square', to: '/chat' },
  { label: '需求点', icon: 'i-lucide-git-branch', to: '/requirement-points' },
  { label: '功能用例', icon: 'i-lucide-list-checks', to: '/functional-cases' },
  { label: '接口用例', icon: 'i-lucide-code-xml', to: '/api-cases' },
  { label: '契约', icon: 'i-lucide-file-text', to: '/contracts' },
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
  projects.value = await api.projects()
  const saved = Number(localStorage.getItem('pid'))
  pid.value = projects.value.some(p => p.id === saved) ? saved : (projects.value[0]?.id || null)
  if (pid.value) localStorage.setItem('pid', pid.value)
  aiMode.value = (await api.health()).ai_mode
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
function onProject(v) { pid.value = v; localStorage.setItem('pid', v) }
async function create() {
  try {
    const p = await api.createProject(form.value)
    showCreate.value = false; pid.value = p.id; localStorage.setItem('pid', p.id)
    form.value = { name: '', asset_repo_path: '' }
    message.success(`项目已创建，资产仓库：${p.asset_repo_path}`); load()
  } catch (e) { message.error(errText(e)) }
}
function openEdit() {
  const p = currentProject.value
  if (!p) return
  editForm.value = { name: p.name, asset_repo_path: p.asset_repo_path }
  showEdit.value = true
}
async function saveEdit() {
  try {
    const p = await api.updateProject(pid.value, editForm.value)
    showEdit.value = false
    message.success(`项目已更新，资产仓库：${p.asset_repo_path}`); load()
  } catch (e) { message.error(errText(e)) }
}
onMounted(load)
// 设置页改完配置切页时刷新 mock/real 徽标
watch(() => route.path, async () => { aiMode.value = (await api.health()).ai_mode })
</script>
