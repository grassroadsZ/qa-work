<template>
  <UAlert v-if="!pid" color="info" title="请先选择或新建项目" variant="subtle" />
  <div v-else class="chat-layout">
    <div class="conv-list">
      <UButton color="primary" variant="solid" block style="margin-bottom:10px" @click="newConv">新建对话</UButton>
      <UAlert v-if="aiMode === 'mock'" color="warning" class="mb-2.5" variant="subtle"
              title="mock 模型模式" description="未配置 Magpie 网关，本地规则生成器替身（同一状态机/门禁链路）" />
      <div v-for="c in conversations" :key="c.id" class="conv-item"
           :class="{ active: c.id === cid }" @click="open(c.id)">
        <div class="conv-title">{{ c.title }}</div>
        <UBadge size="sm">
          {{ { idle: '空闲', awaiting_plan_confirm: '待确认计划', reviewing_draft: '草案评审中' }[c.stage] }}
        </UBadge>
      </div>
    </div>

    <div class="chat-main">
      <div class="toolbar" style="margin-bottom:8px">
        <strong>{{ conv?.title || '对话' }}</strong>
        <UBadge v-if="conv" size="sm">{{ conv.stage }}</UBadge>
        <span class="spacer" />
        <span>计划自动确认</span>
        <USwitch v-model="autoConfirm" @update:model-value="toggleAuto" />
      </div>

      <div ref="scrollBox" class="messages">
        <p v-if="!messages.length" class="muted">
          粘贴需求文字发送，或上传需求文档（.docx/.md），AI 先出计划、确认后生成草案；也可以说「为 FC-0001 生成接口用例」。
        </p>
        <div v-for="m in messages" :key="m.id" class="msg" :class="m.role">
          <div class="bubble">
            <UBadge size="sm" :color="{ user: 'primary', assistant: 'success', system: 'neutral' }[m.role]">
              {{ { user: '我', assistant: 'AI', system: '系统' }[m.role] }}{{ m.model_name ? ' · ' + m.model_name : '' }}
            </UBadge>
            <div style="white-space:pre-wrap;margin:6px 0">{{ m.content }}</div>
            <div v-if="m.referenced_files?.length" style="margin:4px 0">
              <UBadge color="warning" v-for="f in m.referenced_files" :key="f" size="sm" style="margin-right:4px">@{{ f }}</UBadge>
            </div>
            <UButton color="primary" variant="link" size="xs" @click="saveKnowledge(m)">存入知识库</UButton>
            <UAccordion v-if="m.tool_calls?.length" class="mt-1.5 text-left"
                        :items="[{ label: `工具调用 (${m.tool_calls.length})`, slot: 'tools' }]">
              <template #tools>
                <p v-for="(t, i) in m.tool_calls" :key="i" class="mono">
                  {{ t.tool }}{{ t.input ? '(' + t.input + ')' : '' }} → {{ t.output }}
                </p>
              </template>
            </UAccordion>
            <DraftCard v-if="m.draft_id" :draft-id="m.draft_id" :refresh-key="refreshKey" @changed="reload" />
          </div>
        </div>

        <UCard v-if="conv?.stage === 'awaiting_plan_confirm' && conv.pending_plan" class="plan-card">
          <template #header><strong>生成计划（待确认）</strong></template>
          <p>{{ conv.pending_plan.summary }}</p>
          <ul><li v-for="i in conv.pending_plan.items" :key="i">{{ i }}</li></ul>
          <p v-if="conv.pending_plan.apis?.length">接口：{{ conv.pending_plan.apis.join('、') }}</p>
          <p v-if="conv.pending_plan.clarifications?.length" class="warn-text">
            待确认：{{ conv.pending_plan.clarifications.join('；') }}
          </p>
          <div v-for="c in conv.pending_plan.conflicts || []" :key="c.id" class="conflict-box">
            <p style="margin:4px 0"><b>口径冲突待裁决：{{ c.topic }}</b></p>
            <p style="margin:4px 0">新口径：{{ c.new_claim }}（{{ c.new_source }}）</p>
            <p style="margin:4px 0">旧口径：{{ c.existing_claim }}（{{ c.existing_source }}）</p>
            <div style="display:flex;gap:8px">
              <UInput v-model="rulings[c.id]" placeholder="裁决结论" style="flex:1" />
              <UButton color="warning" variant="solid" @click="ruleConflict(c)">裁决生成知识草案</UButton>
            </div>
          </div>
          <div style="display:flex;gap:8px;margin-top:10px">
            <UButton color="primary" variant="solid" :loading="busy" @click="confirmPlan">确认生成草案</UButton>
            <UButton color="neutral" variant="outline" @click="cancel">取消计划</UButton>
          </div>
        </UCard>
      </div>

      <div v-if="referencedFiles.length" style="margin-top:8px">
        <UBadge color="warning" v-for="f in referencedFiles" :key="f" class="mr-1.5">
          @{{ f }}
          <UButton color="warning" variant="link" size="xs" icon="i-lucide-x" class="p-0"
                   @click="referencedFiles = referencedFiles.filter(x => x !== f)" />
        </UBadge>
      </div>
      <div v-if="suggestions.length" class="suggestions">
        <div v-for="sug in suggestions" :key="sug.file_path" class="suggestion"
             @click="pickSuggestion(sug)">
          <UBadge size="sm">
            {{ { requirement: '需求', functional_case: '功能用例', knowledge: '知识' }[sug.type] }}</UBadge>
          {{ sug.title }} <span class="muted">{{ sug.file_path }}</span>
        </div>
      </div>
      <div class="composer">
        <input ref="fileInput" type="file" accept=".docx,.md,.txt" class="hidden"
               @change="(e) => { upload(e.target.files[0]); e.target.value = '' }" />
        <UButton color="neutral" variant="outline" icon="i-lucide-upload" @click="fileInput.click()">上传需求</UButton>
        <div style="flex:1;min-width:0"><UTextarea class="w-full" v-model="input" :rows="3" placeholder="粘贴需求 / 生成指令 / 草案修改意见；输入 @ 引用需求/功能用例/知识文件（Enter 发送）" @update:model-value="onInput" @keydown.enter.exact.prevent="send" /></div>
        <UButton color="primary" variant="solid" :loading="busy" @click="send">发送</UButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const route = useRoute()
const conversations = ref([]), conv = ref(null), messages = ref([]), cid = ref(null)
const input = ref(route.query.prefill || ''), busy = ref(false), aiMode = ref('')
const autoConfirm = ref(false), refreshKey = ref(0), scrollBox = ref(null)
const referencedFiles = ref([]), suggestions = ref([]), rulings = ref({}), fileInput = ref(null)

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
    await api.sendMessage(cid.value, input.value, referencedFiles.value)
    input.value = ''; referencedFiles.value = []; suggestions.value = []
    await reload()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function confirmPlan() {
  busy.value = true
  try { await api.confirmPlan(cid.value); await reload() }
  catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function cancel() { await api.cancelPlan(cid.value); await reload() }
async function upload(file) {
  try {
    const r = await api.uploadRequirement(props.pid, file)
    message.success(`需求已落盘 ${r.file_path}`)
    input.value = `根据需求文件 ${r.file_path} 生成功能用例`
    await send()
  } catch (e) { message.error(errText(e)) }
}
async function onInput(v) {
  const m = /@([^\s@]*)$/.exec(v || '')
  suggestions.value = m ? await api.assetSuggest(props.pid, m[1]) : []
}
function pickSuggestion(sug) {
  if (!referencedFiles.value.includes(sug.file_path)) referencedFiles.value.push(sug.file_path)
  input.value = input.value.replace(/@[^\s@]*$/, '')
  suggestions.value = []
}
async function saveKnowledge(m) {
  if (!cid.value) return
  try {
    await api.saveKnowledgeFromChat(cid.value, { content: m.content, message_id: m.id })
    message.success('知识草案已生成，采纳后落入知识库')
    await reload()
  } catch (e) { message.error(errText(e)) }
}
async function ruleConflict(c) {
  if (!rulings.value[c.id]) return message.warning('先写裁决结论')
  try {
    await api.ruleConflict(c.id, rulings.value[c.id])
    message.success('裁决草案已生成，采纳后旧条目 deprecated')
    await reload()
  } catch (e) { message.error(errText(e)) }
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
.chat-layout { display: flex; gap: 18px; height: calc(100vh - 205px); }
.conv-list { width: 238px; flex: none; overflow: auto; padding-right: 4px; }
.conv-item { padding: 10px 12px; cursor: pointer; border-radius: 12px; margin-bottom: 6px;
  background: #fff; border: 1px solid #d8e2dd; }
.conv-item:hover { border-color: #9fc9bb; }
.conv-item.active { background: #e3f0eb; border-color: #0e6b5c; }
.conv-title { margin-bottom: 6px; word-break: break-all; }
.chat-main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.messages { flex: 1; overflow: auto; padding-right: 6px; }
.msg { display: flex; margin: 12px 0; }
.msg.user { justify-content: flex-end; }
.bubble { max-width: min(860px, 92%); background: #fff; border: 1px solid #d8e2dd;
  border-radius: 16px; padding: 12px 16px; }
.msg.user .bubble { background: #e3f0eb; border-color: #bcd8cf; border-bottom-right-radius: 4px; }
.msg.assistant .bubble { border-bottom-left-radius: 4px; }
.plan-card { border: 1px solid #e3c58f; border-left: 4px solid #c47b12; border-radius: 14px; }
.conflict-box { border: 1px solid #ecd9ae; border-radius: 10px; padding: 10px; margin: 8px 0; }
.suggestions { border: 1px solid #d8e2dd; border-radius: 12px; background: #fff;
  margin-top: 8px; max-height: 180px; overflow: auto; }
.suggestion { padding: 8px 12px; cursor: pointer; }
.suggestion:hover { background: #eef5f2; }
.composer { display: flex; gap: 8px; margin-top: 10px; align-items: flex-end; }
@media (max-width: 820px) {
  .chat-layout { flex-direction: column; height: auto; }
  .conv-list { width: auto; max-height: 180px; }
  .messages { min-height: 300px; }
}
</style>
