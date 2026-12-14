<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <el-table :data="rows" @row-click="open" style="cursor:pointer">
      <el-table-column prop="service" label="服务" width="160" />
      <el-table-column prop="method" label="方法" width="90" />
      <el-table-column prop="path" label="路径" />
      <el-table-column prop="summary" label="说明" />
    </el-table>
    <el-drawer v-model="show" :title="detail?.api_key" size="55%">
      <template v-if="detail">
        <template v-for="sec in sections" :key="sec.key">
          <h4>{{ sec.label }}</h4>
          <el-table :data="detail[sec.key]" size="small">
            <el-table-column prop="path" label="字段" />
            <el-table-column prop="type" label="类型" width="90" />
            <el-table-column label="必填" width="70"><template #default="{ row }">{{ row.required ? '是' : '' }}</template></el-table-column>
            <el-table-column prop="description" label="说明" />
          </el-table>
        </template>
      </template>
    </el-drawer>
  </template>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), detail = ref(null), show = ref(false)
const sections = [
  { key: 'path_params', label: '路径参数' }, { key: 'query', label: 'Query 参数' },
  { key: 'headers', label: '请求头' }, { key: 'body_fields', label: '请求体字段' },
  { key: 'response_fields', label: '响应字段' },
]
async function open(row) { detail.value = await api.contractDetail(props.pid, row.api_key); show.value = true }
onMounted(async () => { if (props.pid) rows.value = await api.contracts(props.pid) })
</script>
