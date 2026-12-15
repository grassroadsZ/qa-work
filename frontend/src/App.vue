<template>
  <UApp>
    <div class="flex min-h-screen flex-col">
      <UHeader mode="slideover" :ui="{ root: 'bg-[#0a2a25]/92 backdrop-blur-md border-b border-white/10 text-white sticky top-0 z-50',
                                   container: 'max-w-none px-4 sm:px-6 gap-3' }">
        <template #left>
          <RouterLink to="/chat" class="flex items-center gap-2.5 shrink-0">
            <span class="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-[#12836f] to-[#0a5749] shadow-lg shadow-black/20">
              <UIcon name="i-lucide-shield-check" class="size-5 text-[#5fd3b3]" />
            </span>
            <span class="leading-tight">
              <span class="block text-[17px] font-bold tracking-wide text-white">qa-work</span>
              <span class="hidden text-[11px] text-[#8fb8ab] xl:block">对话驱动的测试平台</span>
            </span>
          </RouterLink>
        </template>

        <UNavigationMenu :items="navItems" orientation="horizontal"
                         :ui="{ link: 'text-[#c4ddd4] hover:text-white hover:bg-white/8 data-[active]:text-[#5fd3b3] data-[active]:bg-white/10 rounded-lg px-3 transition-colors',
                                linkLeadingIcon: 'size-4' }" />

        <template #right>
          <UBadge v-if="aiMode === 'mock'" color="warning" variant="subtle" class="hidden shrink-0 whitespace-nowrap lg:inline-flex"
                  title="未配置 Magpie 网关，本地规则生成器替身">
            mock 模型
          </UBadge>
          <USelect v-model="pid" :items="projectOptions" placeholder="选择项目"
                   class="hidden w-40 shrink-0 md:block" @update:model-value="onProject" />
          <UButton color="neutral" variant="soft" icon="i-lucide-plus" class="hidden shrink-0 whitespace-nowrap md:inline-flex"
                   :ui="{ base: 'bg-white/10 text-white hover:bg-white/18 ring-white/15' }"
                   @click="showCreate = true">新建项目</UButton>
          <UButton color="error" variant="soft" icon="i-lucide-trash-2" class="hidden shrink-0 whitespace-nowrap md:inline-flex"
                   :disabled="!pid" @click="removeProject">删除项目</UButton>
        </template>

        <template #body>
          <div class="flex flex-col gap-4 p-2">
            <UNavigationMenu :items="navItems" orientation="vertical" />
            <USeparator />
            <USelect v-model="pid" :items="projectOptions" placeholder="选择项目" class="w-full"
                     @update:model-value="onProject" />
            <div class="flex gap-2">
              <UButton color="primary" icon="i-lucide-plus" class="flex-1 justify-center"
                       @click="showCreate = true">新建项目</UButton>
              <UButton color="error" variant="soft" icon="i-lucide-trash-2" class="flex-1 justify-center"
                       :disabled="!pid" @click="removeProject">删除项目</UButton>
            </div>
            <UBadge v-if="aiMode === 'mock'" color="warning" variant="subtle" class="self-start">
              mock 模型模式：未配置 Magpie 网关
            </UBadge>
          </div>
        </template>
      </UHeader>

      <main class="mx-auto w-full max-w-[1600px] flex-1 px-4 py-5 sm:px-6">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" :key="`${pid}-${$route.path}`" :pid="pid" />
          </Transition>
        </RouterView>
      </main>

      <footer class="border-t border-[#d8e2dd] px-6 py-3 text-center text-xs text-[#7a8d86]">
        需求 → 功能用例 → 接口用例 · Git 为唯一事实源
      </footer>
    </div>

    <UModal v-model:open="showCreate" title="新建项目" :ui="{ content: 'max-w-md' }">
      <template #body>
        <div class="flex flex-col gap-4">
          <UFormField label="项目名"><UInput v-model="form.name" class="w-full" /></UFormField>
          <UFormField label="资产仓库路径">
            <UInput v-model="form.asset_repo_path" placeholder="/path/to/asset-repo" class="w-full" />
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
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { message, confirm, confirmState, settleConfirm } from './ui'

const route = useRoute()
const projects = ref([]), pid = ref(null), showCreate = ref(false), aiMode = ref('')
const form = ref({ name: '', asset_repo_path: '' })

const navItems = computed(() => [
  { label: '对话', icon: 'i-lucide-messages-square', to: '/chat', active: route.path === '/chat' },
  { label: '功能用例', icon: 'i-lucide-list-checks', to: '/functional-cases', active: route.path === '/functional-cases' },
  { label: '接口用例', icon: 'i-lucide-code-xml', to: '/api-cases', active: route.path === '/api-cases' || route.path.startsWith('/reports') },
  { label: '契约', icon: 'i-lucide-file-text', to: '/contracts', active: route.path === '/contracts' },
  { label: '环境', icon: 'i-lucide-server', to: '/environments', active: route.path === '/environments' },
  { label: '知识库', icon: 'i-lucide-library', to: '/knowledge', active: route.path === '/knowledge' },
])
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
function onProject(v) { localStorage.setItem('pid', v) }
async function create() {
  const p = await api.createProject(form.value)
  showCreate.value = false; pid.value = p.id; localStorage.setItem('pid', p.id)
  message.success('项目已创建，资产仓库已初始化'); load()
}
onMounted(load)
</script>
