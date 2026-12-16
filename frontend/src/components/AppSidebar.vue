<template>
  <div class="flex h-full flex-col border-r border-[#d9d9df] bg-white text-[#111111]">
    <!-- 标识：纯黑底白图标 -->
    <RouterLink to="/overview" class="flex items-center gap-3 px-6 pb-4 pt-6" @click="$emit('navigate')">
      <span class="grid size-9 shrink-0 place-items-center rounded-[10px] bg-[#111111]">
        <UIcon name="i-lucide-shield-check" class="size-5 text-white" />
      </span>
      <span class="leading-tight">
        <span class="block text-[17px] font-semibold tracking-[-0.02em]">qa-work</span>
        <span class="block text-xs text-[#515156]">对话驱动的测试平台</span>
      </span>
    </RouterLink>

    <!-- 项目 -->
    <div class="mx-4 min-w-0 overflow-hidden rounded-2xl border border-[#d9d9df] bg-[#f5f5f7] p-4">
      <div class="mb-2 flex items-center gap-1.5 text-xs text-[#515156]">
        <UIcon name="i-lucide-folder-git-2" class="size-3.5 shrink-0" /> 当前项目
        <span class="flex-1" />
        <UButton color="neutral" variant="ghost" icon="i-lucide-trash-2" size="xs"
                 class="-my-1 shrink-0 px-1 text-[#c0392b]"
                 :disabled="!pid" aria-label="删除项目" title="删除项目" @click="$emit('remove')" />
      </div>
      <USelect :model-value="pid" :items="projectOptions" placeholder="选择项目" class="w-full"
               @update:model-value="$emit('update:pid', $event)" />
      <div v-if="assetPath" class="mt-2 flex items-start gap-1">
        <p class="min-w-0 flex-1 truncate font-mono text-[11px] leading-relaxed text-[#515156]"
           :title="assetPath">资产仓库：{{ assetPath }}</p>
        <UButton color="neutral" variant="ghost" size="xs" class="-my-0.5 shrink-0 px-1"
                 :icon="copied ? 'i-lucide-check' : 'i-lucide-copy'"
                 aria-label="复制资产仓库完整路径" title="复制完整路径" @click="copyAssetPath" />
      </div>
      <div class="mt-3 flex min-w-0 gap-2">
        <UButton color="neutral" variant="outline" icon="i-lucide-plus" size="sm"
                 class="min-w-0 flex-1 justify-center whitespace-nowrap px-2"
                 @click="$emit('create')">新建项目</UButton>
        <UButton color="neutral" variant="outline" icon="i-lucide-pencil" size="sm"
                 class="min-w-0 flex-1 justify-center whitespace-nowrap px-2"
                 :disabled="!pid" @click="$emit('edit')">编辑项目</UButton>
      </div>
    </div>

    <!-- 垂直菜单 -->
    <nav class="mt-6 flex-1 overflow-y-auto px-4">
      <UNavigationMenu :items="navItems" orientation="vertical"
                       :ui="{ list: 'flex flex-col gap-1',
                              link: 'rounded-[10px] px-3 py-2.5 text-sm text-[#111111] hover:bg-[#f5f5f7] data-[active]:before:bg-[#f5f5f7] data-[active]:font-semibold data-[active]:text-[#0e6b5c]',
                              linkLeadingIcon: 'size-[18px] shrink-0 text-[#515156]' }" />
    </nav>

    <!-- 底部 -->
    <div class="border-t border-[#e3e3e8] px-6 py-4">
      <p v-if="aiMode === 'mock'" class="mb-1 text-xs text-[#8f4c04]"
         title="未配置 Magpie 网关，本地规则生成器替身">本地规则模型，未接网关</p>
      <p class="whitespace-nowrap text-[11px] leading-relaxed text-[#515156]">
        需求 → 需求点 → 功能用例<br>→ 接口用例 · 资产存 Git 仓库
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { message } from '../ui'
const props = defineProps({
  pid: { type: [Number, null], default: null },
  projectOptions: { type: Array, default: () => [] },
  navItems: { type: Array, default: () => [] },
  aiMode: { type: String, default: '' },
  assetPath: { type: String, default: '' },
})
defineEmits(['update:pid', 'create', 'remove', 'edit', 'navigate'])
const copied = ref(false)
async function copyAssetPath() {
  try {
    await navigator.clipboard.writeText(props.assetPath)
  } catch {  // 非安全上下文（http 隧道）无 clipboard API，走临时 textarea 兜底
    const ta = document.createElement('textarea')
    ta.value = props.assetPath
    document.body.appendChild(ta); ta.select()
    document.execCommand('copy'); ta.remove()
  }
  copied.value = true
  message.success('资产仓库路径已复制')
  setTimeout(() => { copied.value = false }, 1600)
}
</script>
