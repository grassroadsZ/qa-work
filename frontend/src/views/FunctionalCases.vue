<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
      <span>覆盖率：已同步 {{ cov.summary?.synced ?? 0 }} / 已过期 {{ cov.summary?.stale ?? 0 }} / 未覆盖 {{ cov.summary?.uncovered ?? 0 }}</span>
      <span style="flex:1" />
      <el-upload :show-file-list="false" :before-upload="importExcel" accept=".xlsx,.xls">
        <el-button type="primary">Excel 存量导入</el-button>
      </el-upload>
      <a :href="api.exportFunctionalCases(pid, 'markdown')"><el-button>导出 Markdown</el-button></a>
      <a :href="api.exportFunctionalCases(pid, 'csv')"><el-button>导出 CSV</el-button></a>
    </div>
    <el-table :data="rows" @row-click="open" style="cursor:pointer">
      <el-table-column prop="id" label="编号" width="110" />
      <el-table-column prop="title" label="标题" />
      <el-table-column prop="version" label="版本" width="70" />
      <el-table-column prop="status" label="状态" width="100" />
      <el-table-column label="验证点覆盖">
        <template #default="{ row }">
          <el-tag v-for="vp in row.verification_points" :key="vp.id" style="margin-right:6px"
            :type="vp.coverage_status === 'synced' ? 'success' : vp.coverage_status === 'stale' ? 'warning' : 'danger'">
            {{ vp.id }} {{ {synced:'已同步',stale:'已过期',uncovered:'未覆盖'}[vp.coverage_status] }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>
    <el-dialog v-model="showImport" title="Excel 导入结果（草案逐条采纳）" width="760px">
      <p v-if="importResult">共解析 {{ importResult.total }} 条，生成草案 {{ importResult.created.length }} 条，
        跳过 {{ importResult.skipped.length }} 条；列映射 {{ JSON.stringify(importResult.column_mapping) }}</p>
      <p v-for="(sk, i) in importResult?.skipped || []" :key="i" style="color:#e6a23c">
        跳过 {{ sk.sheet }} 第 {{ sk.row }} 行：{{ sk.reason }}</p>
      <DraftCard v-for="d in importResult?.created || []" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
    </el-dialog>
    <el-drawer v-model="show" :title="detail?.id + ' ' + detail?.title" size="50%">
      <template v-if="detail">
        <h4>前置条件</h4><ol><li v-for="p in detail.preconditions" :key="p">{{ p }}</li></ol>
        <h4>操作步骤</h4><ol><li v-for="s in detail.steps" :key="s">{{ s }}</li></ol>
        <h4>验证点</h4>
        <p v-for="vp in detail.verification_points" :key="vp.id"><b>{{ vp.id }}</b>：{{ vp.expect }}</p>
        <h4>关联接口用例</h4><p>{{ detail.api_cases?.join(', ') || '无' }}</p>
      </template>
    </el-drawer>
  </template>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'
import { ElMessage } from 'element-plus'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), cov = ref({}), detail = ref(null), show = ref(false)
const showImport = ref(false), importResult = ref(null), refreshKey = ref(0)
async function open(row) { detail.value = await api.functionalCase(props.pid, row.id); show.value = true }
async function load() {
  if (!props.pid) return
  rows.value = await api.functionalCases(props.pid); cov.value = await api.coverage(props.pid)
  refreshKey.value++
}
async function importExcel(file) {
  try {
    importResult.value = await api.importExcel(props.pid, file)
    showImport.value = true
    ElMessage.success(`已生成 ${importResult.value.created.length} 条功能用例草案，逐条采纳`)
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  return false
}
onMounted(load)
</script>
