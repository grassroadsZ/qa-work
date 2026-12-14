<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <div v-else style="display:flex;gap:16px;height:calc(100vh - 120px)">
    <div style="width:230px;border-right:1px solid #e4e7ed;padding-right:12px;overflow:auto">
      <el-button type="primary" style="width:100%;margin-bottom:8px" @click="newConv">新建对话</el-button>
      <el-alert v-if="aiMode === 'mock'" title="mock 模型模式：未配置 Magpie 网关，本地规则生成器替身（同一状态机/门禁链路）" type="warning" :closable="false" style="margin-bottom:8px" />
      <div v-for="c in conversations" :key="c.id" @click="open(c.id)"
           :style="{ padding: '8px', cursor: 'pointer', borderRadius: '4px', background: c.id === cid ? '#ecf5ff' : '' }">
        <div>{{ c.title }}</div>
        <el-tag size="small" type="info">{{ { idle: '空闲', awaiting_plan_confirm: '待确认计划', reviewing_draft: '草案评审中' }[c.stage] }}</el-tag>
      </div>
    </div>

    <div style="flex:1;display:flex;flex-direction:column;min-width:0">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px">
        <strong>{{ conv?.title || '对话' }}</strong>
        <el-tag v-if="conv" size="small">{{ conv.stage }}</el-tag>
        <span style="flex:1" />
        <span>计划自动确认</span>
        <el-switch v-model="autoConfirm" @change="toggleAuto" />
      </div>

      <div ref="scrollBox" style="flex:1;overflow:auto;padding-right:8px">
        <p v-if="!messages.length" style="color:#909399">
          粘贴需求文字发送，或上传需求文档（.docx/.md），AI 先出计划、确认后生成草案；也可以说「为 FC-0001 生成接口用例」。
        </p>
        <div v-for="m in messages" :key="m.id" :style="{ textAlign: m.role === 'user' ? 'right' : 'left', margin: '10px 0' }">
          <el-tag size="small" :type="{ user: 'primary', assistant: 'success', system: 'info' }[m.role]">
            {{ { user: '我', assistant: 'AI', system: '系统' }[m.role] }}{{ m.model_name ? ' · ' + m.model_name : '' }}
          </el-tag>
          <div style="white-space:pre-wrap;margin:4px 0">{{ m.content }}</div>
          <div v-if="m.referenced_files?.length" style="margin:4px 0">
            <el-tag v-for="f in m.referenced_files" :key="f" size="small" type="warning"
                    style="margin-right:4px">@{{ f }}</el-tag>
          </div>
          <el-button size="small" text type="primary" @click="saveKnowledge(m)">存入知识库</el-button>
          <el-collapse v-if="m.tool_calls?.length" style="text-align:left">
            <el-collapse-item :title="`工具调用 (${m.tool_calls.length})`">
              <p v-for="(t, i) in m.tool_calls" :key="i" class="mono">
                {{ t.tool }}{{ t.input ? '(' + t.input + ')' : '' }} → {{ t.output }}
              </p>
            </el-collapse-item>
          </el-collapse>
          <DraftCard v-if="m.draft_id" :draft-id="m.draft_id" :refresh-key="refreshKey" @changed="reload" />
        </div>

        <el-card v-if="conv?.stage === 'awaiting_plan_confirm' && conv.pending_plan" shadow="never" style="border-color:#e6a23c">
          <template #header><strong>生成计划（待确认）</strong></template>
          <p>{{ conv.pending_plan.summary }}</p>
          <ul><li v-for="i in conv.pending_plan.items" :key="i">{{ i }}</li></ul>
          <p v-if="conv.pending_plan.apis?.length">接口：{{ conv.pending_plan.apis.join('、') }}</p>
          <p v-if="conv.pending_plan.clarifications?.length" style="color:#e6a23c">
            待确认：{{ conv.pending_plan.clarifications.join('；') }}
          </p>
          <div v-for="c in conv.pending_plan.conflicts || []" :key="c.id"
               style="border:1px solid #f5dab1;border-radius:4px;padding:8px;margin:8px 0">
            <p style="margin:4px 0"><b>口径冲突待裁决：{{ c.topic }}</b></p>
            <p style="margin:4px 0">新口径：{{ c.new_claim }}（{{ c.new_source }}）</p>
            <p style="margin:4px 0">旧口径：{{ c.existing_claim }}（{{ c.existing_source }}）</p>
            <div style="display:flex;gap:8px">
              <el-input v-model="rulings[c.id]" placeholder="裁决结论" style="flex:1" />
              <el-button type="warning" @click="ruleConflict(c)">裁决生成知识草案</el-button>
            </div>
          </div>
          <el-button type="primary" :loading="busy" @click="confirm">确认生成草案</el-button>
          <el-button @click="cancel">取消计划</el-button>
        </el-card>
      </div>

      <div v-if="referencedFiles.length" style="margin-top:8px">
        <el-tag v-for="f in referencedFiles" :key="f" closable type="warning"
                style="margin-right:6px" @close="referencedFiles = referencedFiles.filter(x => x !== f)">
          @{{ f }}</el-tag>
      </div>
      <div v-if="suggestions.length" style="border:1px solid #e4e7ed;border-radius:4px;margin-top:8px;max-height:180px;overflow:auto">
        <div v-for="sug in suggestions" :key="sug.file_path" @click="pickSuggestion(sug)"
             style="padding:6px 10px;cursor:pointer">
          <el-tag size="small">{{ { requirement: '需求', functional_case: '功能用例', knowledge: '知识' }[sug.type] }}</el-tag>
          {{ sug.title }} <span style="color:#909399">{{ sug.file_path }}</span>
        </div>
      </div>
      <div style="display:flex;gap:8px;margin-top:8px;align-items:flex-end">
        <el-upload :show-file-list="false" :before-upload="upload" accept=".docx,.md,.txt">
          <el-button>上传需求</el-button>
        </el-upload>
        <el-input v-model="input" type="textarea" :rows="3" style="flex:1"
                  placeholder="粘贴需求 / 生成指令 / 草案修改意见；输入 @ 引用需求/功能用例/知识文件（Enter 发送）"
                  @input="onInput" @keydown.enter.exact.prevent="send" />
        <el-button type="primary" :loading="busy" @click="send">发送</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const route = useRoute()
const conversations = ref([]), conv = ref(null), messages = ref([]), cid = ref(null)
const input = ref(route.query.prefill || ''), busy = ref(false), aiMode = ref('')
const autoConfirm = ref(false), refreshKey = ref(0), scrollBox = ref(null)
const referencedFiles = ref([]), suggestions = ref([]), rulings = ref({})

async function loadList() {
  conversations.value = await api.conversations(props.pid)
  aiMode.value = (await api.health()).ai_mode
}
async function open(id) {
  cid.value = id
  conv.value = await api.conversation(id)
  messages.value = conv.value.messages
  autoConfirm.value = conv.value.auto_confirm_plan
  scroll()
}
async function reload() {
  refreshKey.value++
  await loadList()
  if (cid.value) await open(cid.value)
}
async function newConv() {
  const c = await api.createConversation({ project_id: props.pid, title: '对话 ' + new Date().toLocaleTimeString() })
  await loadList(); await open(c.id)
}
async function toggleAuto(v) {
  if (cid.value) conv.value = await api.patchConversation(cid.value, { auto_confirm_plan: v })
}
async function send() {
  if (!input.value.trim()) return
  if (!cid.value) await newConv()
  busy.value = true
  try {
    await api.sendMessage(cid.value, input.value)
    input.value = ''
    await reload()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  busy.value = false
}
async function confirm() {
  busy.value = true
  try { await api.confirmPlan(cid.value); await reload() }
  catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  busy.value = false
}
async function cancel() { await api.cancelPlan(cid.value); await reload() }
async function upload(file) {
  try {
    const r = await api.uploadRequirement(props.pid, file)
    ElMessage.success(`需求已落盘 ${r.file_path}`)
    input.value = `根据需求文件 ${r.file_path} 生成功能用例`
    await send()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  return false
}
function scroll() { nextTick(() => { if (scrollBox.value) scrollBox.value.scrollTop = scrollBox.value.scrollHeight }) }
onMounted(async () => {
  if (!props.pid) return
  await loadList()
  if (conversations.value.length) await open(conversations.value[0].id)
  if (route.query.prefill && route.query.autosend) await send()  // 报告页 AI 分析跳对话自动发送
})
</script>

<style scoped>
.mono { font-family: monospace; font-size: 12px; white-space: pre-wrap; word-break: break-all; }
</style>
