<template>
  <div v-if="allTotal" class="mt-4 flex flex-wrap items-center gap-3" data-testid="list-pager">
    <UPagination :page="page" :total="total" :items-per-page="pageSize" :sibling-count="1"
                 @update:page="$emit('update:page', $event)" />
    <USelect :model-value="pageSize" :items="pageSizeOptions" style="width:110px" aria-label="每页条数"
             @update:model-value="$emit('update:pageSize', $event)" />
    <span class="text-[13px] text-[#515156]">
      筛选后 {{ total }} / 全部 {{ allTotal }} 条 · 第 {{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} 页
    </span>
  </div>
</template>
<script setup>
// 列表分页条（与接口库一致：默认每页 50，可选 20/50/100，显示筛选后/全部计数）
defineProps({
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 50 },
  total: { type: Number, default: 0 },
  allTotal: { type: Number, default: 0 },
})
defineEmits(['update:page', 'update:pageSize'])
const pageSizeOptions = [20, 50, 100].map(n => ({ label: `每页 ${n}`, value: n }))
</script>
