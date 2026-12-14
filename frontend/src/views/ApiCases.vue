<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <el-table :data="rows" @row-click="open" style="cursor:pointer">
      <el-table-column prop="id" label="编号" width="110" />
      <el-table-column prop="title" label="标题" />
      <el-table-column prop="version" label="版本" width="70" />
      <el-table-column prop="status" label="状态" width="100" />
      <el-table-column label="覆盖验证点">
        <template #default="{ row }">{{ (row.covers || []).map(c => c.point).join(', ') }}</template>
      </el-table-column>
      <el-table-column label="步骤数" width="80">
        <template #default="{ row }">{{ (row.setup || []).length + (row.steps || []).length }}</template>
      </el-table-column>
    </el-table>
    <el-drawer v-model="show" :title="detail?.id + ' ' + detail?.title" size="55%">
      <pre v-if="detail" style="white-space:pre-wrap">{{ detail.raw_yaml }}</pre>
    </el-drawer>
  </template>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), detail = ref(null), show = ref(false)
async function open(row) { detail.value = await api.apiCase(props.pid, row.id); show.value = true }
onMounted(async () => { if (props.pid) rows.value = await api.apiCases(props.pid) })
</script>
