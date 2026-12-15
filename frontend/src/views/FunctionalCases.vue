<template>
  <n-alert v-if="!pid" type="info" title="请先选择或新建项目" />
  <template v-else>
    <div class="toolbar">
      <span>覆盖率：<b class="ok-text">已同步 {{ cov.summary?.synced ?? 0 }}</b> /
        <b class="warn-text">已过期 {{ cov.summary?.stale ?? 0 }}</b> /
        <b class="err-text">未覆盖 {{ cov.summary?.uncovered ?? 0 }}</b></span>
      <span class="spacer" />
      <n-upload accept=".xlsx,.xls" :show-file-list="false" :default-upload="false"
                @change="({ file }) => importExcel(file.file)">
        <n-button type="primary">Excel 存量导入</n-button>
      </n-upload>
      <a :href="api.exportFunctionalCases(pid, 'markdown')"><n-button>导出 Markdown</n-button></a>
      <a :href="api.exportFunctionalCases(pid, 'csv')"><n-button>导出 CSV</n-button></a>
    </div>
    <n-data-table :columns="columns" :data="rows" :row-key="r => r.id"
                  :row-props="rowProps" :bordered="false" class="page-card" />
    <n-modal v-model:show="showImport" preset="card" title="Excel 导入结果（草案逐条采纳）"
             style="width:min(760px,94vw)">
      <p v-if="importResult">共解析 {{ importResult.total }} 条，生成草案 {{ importResult.created.length }} 条，
        跳过 {{ importResult.skipped.length }} 条；列映射 {{ JSON.stringify(importResult.column_mapping) }}</p>
      <p v-for="(sk, i) in importResult?.skipped || []" :key="i" class="warn-text">
        跳过 {{ sk.sheet }} 第 {{ sk.row }} 行：{{ sk.reason }}</p>
      <DraftCard v-for="d in importResult?.created || []" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
    </n-modal>
    <n-drawer v-model:show="show" width="min(640px,92vw)">
      <n-drawer-content :title="detail ? detail.id + ' ' + detail.title : ''" closable>
        <template v-if="detail">
          <h4>前置条件</h4><ol><li v-for="p in detail.preconditions" :key="p">{{ p }}</li></ol>
          <h4>操作步骤</h4><ol><li v-for="s in detail.steps" :key="s">{{ s }}</li></ol>
          <h4>验证点</h4>
          <p v-for="vp in detail.verification_points" :key="vp.id"><b>{{ vp.id }}</b>：{{ vp.expect }}</p>
          <h4>关联接口用例</h4><p>{{ detail.api_cases?.join(', ') || '无' }}</p>
        </template>
      </n-drawer-content>
    </n-drawer>
  </template>
</template>
<script setup>
import { ref, h, onMounted } from 'vue'
import { NAlert, NButton, NUpload, NDataTable, NModal, NDrawer, NDrawerContent, NTag, NSpace } from 'naive-ui'
import { api } from '../api'
import { message, errText } from '../ui'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), cov = ref({}), detail = ref(null), show = ref(false)
const showImport = ref(false), importResult = ref(null), refreshKey = ref(0)
const covLabel = { synced: '已同步', stale: '已过期', uncovered: '未覆盖' }
const covType = { synced: 'success', stale: 'warning', uncovered: 'error' }
const columns = [
  { title: '编号', key: 'id', width: 110 },
  { title: '标题', key: 'title' },
  { title: '版本', key: 'version', width: 70 },
  { title: '状态', key: 'status', width: 100 },
  { title: '验证点覆盖', key: 'vp', render: (row) => h(NSpace, { size: 6 }, {
      default: () => (row.verification_points || []).map(vp =>
        h(NTag, { size: 'small', type: covType[vp.coverage_status], bordered: false },
          { default: () => `${vp.id} ${covLabel[vp.coverage_status]}` })) }) },
]
const rowProps = (row) => ({ style: 'cursor:pointer', onClick: () => open(row) })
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
    message.success(`已生成 ${importResult.value.created.length} 条功能用例草案，逐条采纳`)
  } catch (e) { message.error(errText(e)) }
}
onMounted(load)
</script>
