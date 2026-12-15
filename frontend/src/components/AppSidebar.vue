<template>
  <div class="flex h-full flex-col bg-gradient-to-b from-[#0a2a25] via-[#0a332c] to-[#06231f] text-white">
    <!-- logo -->
    <RouterLink to="/chat" class="flex items-center gap-2.5 px-5 pb-4 pt-5" @click="$emit('navigate')">
      <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#12836f] to-[#0a5749] shadow-lg shadow-black/25">
        <UIcon name="i-lucide-shield-check" class="size-5.5 text-[#5fd3b3]" />
      </span>
      <span class="leading-tight">
        <span class="block text-lg font-bold tracking-wide">qa-work</span>
        <span class="block text-[11px] text-[#8fb8ab]">对话驱动的测试平台</span>
      </span>
    </RouterLink>

    <!-- 项目 -->
    <div class="mx-4 rounded-2xl border border-white/10 bg-white/5 p-3">
      <div class="mb-2 flex items-center gap-1.5 text-[11px] font-medium tracking-wider text-[#8fb8ab]">
        <UIcon name="i-lucide-folder-git-2" class="size-3.5" /> 当前项目
      </div>
      <USelect :model-value="pid" :items="projectOptions" placeholder="选择项目" class="w-full"
               @update:model-value="$emit('update:pid', $event)" />
      <p v-if="assetPath" class="mt-2 break-all text-[11px] leading-relaxed text-[#8fb8ab]"
         :title="assetPath">资产仓库：{{ assetPath }}</p>
      <div class="mt-2.5 flex gap-2">
        <UButton color="neutral" variant="soft" icon="i-lucide-plus" class="flex-1 justify-center whitespace-nowrap"
                 :ui="{ base: 'bg-white/10 text-white hover:bg-white/18 ring-white/15' }"
                 @click="$emit('create')">新建项目</UButton>
        <UButton color="error" variant="soft" icon="i-lucide-trash-2" class="flex-1 justify-center whitespace-nowrap"
                 :disabled="!pid" @click="$emit('remove')">删除项目</UButton>
      </div>
      <UButton color="neutral" variant="soft" icon="i-lucide-pencil" class="mt-2 w-full justify-center whitespace-nowrap"
               :ui="{ base: 'bg-white/10 text-white hover:bg-white/18 ring-white/15' }"
               :disabled="!pid" @click="$emit('edit')">编辑项目</UButton>
    </div>

    <!-- 垂直菜单 -->
    <nav class="mt-5 flex-1 overflow-y-auto px-3">
      <div class="px-2 pb-2 text-[11px] font-medium tracking-wider text-[#8fb8ab]">菜单</div>
      <UNavigationMenu :items="navItems" orientation="vertical"
                       :ui="{ list: 'flex flex-col gap-1',
                              link: 'rounded-xl px-3 py-2.5 text-[14px] text-[#c4ddd4] transition-all duration-200 hover:bg-white/8 hover:text-white data-[active]:before:bg-[#12836f]/45 data-[active]:font-semibold data-[active]:text-[#5fd3b3] data-[active]:shadow-[inset_2px_0_0_#5fd3b3]',
                              linkLeadingIcon: 'size-4.5 shrink-0' }" />
    </nav>

    <!-- 底部 -->
    <div class="border-t border-white/10 px-5 py-4">
      <UBadge v-if="aiMode === 'mock'" color="warning" variant="subtle" class="mb-2"
              title="未配置 Magpie 网关，本地规则生成器替身">
        mock 模型模式
      </UBadge>
      <p class="text-[11px] leading-relaxed text-[#8fb8ab]">
        需求 → 需求点 → 功能用例 → 接口用例<br>Git 为唯一事实源
      </p>
    </div>
  </div>
</template>

<script setup>
defineProps({
  pid: { type: [Number, null], default: null },
  projectOptions: { type: Array, default: () => [] },
  navItems: { type: Array, default: () => [] },
  aiMode: { type: String, default: '' },
  assetPath: { type: String, default: '' },
})
defineEmits(['update:pid', 'create', 'remove', 'edit', 'navigate'])
</script>
