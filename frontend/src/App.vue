<template>
  <el-container style="height:100vh">
    <el-header style="display:flex;align-items:center;gap:12px;border-bottom:1px solid #e4e7ed;flex-wrap:wrap;height:auto;min-height:60px;padding-top:8px;padding-bottom:8px">
      <strong>qa-work</strong>
      <el-select v-model="pid" placeholder="选择项目" style="width:180px;max-width:45vw" @change="onProject">
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-button @click="showCreate = true">新建项目</el-button>
      <el-button type="danger" plain :disabled="!pid" @click="removeProject">删除项目</el-button>
      <el-menu mode="horizontal" :default-active="$route.path" router style="border:none;flex:1;min-width:0;overflow-x:auto">
        <el-menu-item index="/chat">对话</el-menu-item>
        <el-menu-item index="/functional-cases">功能用例</el-menu-item>
        <el-menu-item index="/api-cases">接口用例</el-menu-item>
        <el-menu-item index="/contracts">契约</el-menu-item>
        <el-menu-item index="/environments">环境</el-menu-item>
        <el-menu-item index="/knowledge">知识库</el-menu-item>
      </el-menu>
    </el-header>
    <el-main><router-view :key="pid" :pid="pid" /></el-main>
  </el-container>
  <el-dialog v-model="showCreate" title="新建项目" width="480px">
    <el-form label-width="110px">
      <el-form-item label="项目名"><el-input v-model="form.name" /></el-form-item>
      <el-form-item label="资产仓库路径"><el-input v-model="form.asset_repo_path" placeholder="/path/to/asset-repo" /></el-form-item>
    </el-form>
    <template #footer><el-button type="primary" @click="create">创建</el-button></template>
  </el-dialog>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from './api'
const projects = ref([]), pid = ref(null), showCreate = ref(false)
const form = ref({ name: '', asset_repo_path: '' })
async function load() {
  projects.value = await api.projects()
  const saved = Number(localStorage.getItem('pid'))
  pid.value = projects.value.some(p => p.id === saved) ? saved : (projects.value[0]?.id || null)
  if (pid.value) localStorage.setItem('pid', pid.value)
}
async function removeProject() {
  const p = projects.value.find(x => x.id === pid.value)
  await ElMessageBox.confirm(
    `删除项目「${p?.name}」？只删平台运行时数据（对话/草案/执行记录），资产仓库 ${p?.asset_repo_path} 保留在磁盘上。`,
    '确认删除', { type: 'warning' })
  const r = await api.deleteProject(pid.value)
  ElMessage.success(`项目已删除，资产仓库保留：${r.asset_repo_retained}`)
  localStorage.removeItem('pid'); pid.value = null; await load()
}
function onProject(v) { localStorage.setItem('pid', v) }
async function create() {
  const p = await api.createProject(form.value)
  showCreate.value = false; pid.value = p.id; localStorage.setItem('pid', p.id)
  ElMessage.success('项目已创建，资产仓库已初始化'); load()
}
onMounted(load)
</script>
