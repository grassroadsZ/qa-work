<template>
  <el-container style="height:100vh">
    <el-header style="display:flex;align-items:center;gap:16px;border-bottom:1px solid #e4e7ed">
      <strong>qa-work</strong>
      <el-select v-model="pid" placeholder="选择项目" style="width:220px" @change="onProject">
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-button @click="showCreate = true">新建项目</el-button>
      <el-menu mode="horizontal" :default-active="$route.path" router style="border:none;flex:1">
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
import { ElMessage } from 'element-plus'
import { api } from './api'
const projects = ref([]), pid = ref(null), showCreate = ref(false)
const form = ref({ name: '', asset_repo_path: '' })
async function load() {
  projects.value = await api.projects()
  pid.value = Number(localStorage.getItem('pid')) || projects.value[0]?.id || null
}
function onProject(v) { localStorage.setItem('pid', v) }
async function create() {
  const p = await api.createProject(form.value)
  showCreate.value = false; pid.value = p.id; localStorage.setItem('pid', p.id)
  ElMessage.success('项目已创建，资产仓库已初始化'); load()
}
onMounted(load)
</script>
