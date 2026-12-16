<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <div v-else class="chat-layout">
    <div class="conv-list">
      <UButton color="primary" variant="solid" block style="margin-bottom:10px" :disabled="busy" @click="newConv">新建对话</UButton>
      <UAlert v-if="aiMode === 'mock'" color="warning" class="mock-alert mb-2" variant="subtle"
              title="mock 模型模式" description="未配置 Magpie 网关，本地规则生成器替身；通用任务（巡检/补覆盖/重跑失败）需配置模型后可用" />
      <div v-for="c in mainConversations" :key="c.id" class="conv-item"
           :class="{ active: c.id === cid, locked: busy }" :title="busy ? '生成中，停止或等完成后再切换对话' : ''" @click="!busy && open(c.id)">
        <div class="conv-title">{{ c.title }}</div>
        <span class="flex flex-wrap gap-1.5">
          <UBadge v-if="c.is_main" size="sm" color="primary">主对话</UBadge>
          <UBadge size="sm" color="neutral" variant="subtle">{{ c.message_count ?? 0 }} 条消息</UBadge>
          <UBadge v-if="c.stage !== 'idle'" size="sm">{{ stageLabel(c.stage) }}</UBadge>
        </span>
      </div>
      <template v-if="rpConversations.length">
        <button type="button" class="conv-group-toggle" @click="showRpConvs = !showRpConvs">
          <UIcon :name="showRpConvs ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="size-4" />
          逐需求点补齐的会话（{{ rpConversations.length }}）
        </button>
        <template v-if="showRpConvs">
          <div v-for="c in rpConversations" :key="c.id" class="conv-item conv-item-sub"
               :class="{ active: c.id === cid, locked: busy }" :title="busy ? '生成中，停止或等完成后再切换对话' : ''" @click="!busy && open(c.id)">
            <div class="conv-title">{{ c.title }}</div>
            <UBadge size="sm" color="neutral" variant="subtle">{{ c.message_count ?? 0 }} 条消息</UBadge>
          </div>
        </template>
      </template>
    </div>

    <div class="chat-main">
      <div class="toolbar" style="margin-bottom:8px">
        <strong>{{ conv?.title || '对话' }}</strong>
        <UBadge v-if="conv" size="sm" color="neutral">{{ stageLabel(conv.stage) }}</UBadge>
        <span class="spacer" />
        <UButton v-if="pendingDrafts > 1" color="primary" variant="solid" size="sm"
                 :loading="adoptingAll" @click="adoptAll">
          全部采纳（{{ pendingDrafts }} 条草案）</UButton>
        <span>计划自动确认</span>
        <USwitch v-model="autoConfirm" @update:model-value="toggleAuto" />
      </div>

      <div ref="scrollBox" class="messages">
        <p v-if="!messages.length" class="muted">
          粘贴需求文字发送，或上传需求文档（.docx/.md/.txt），AI 先评审出计划、确认后生成草案；也可以说「为 FC-0001 生成接口用例」。
          通用任务直接说一句话，如「对所有 GET 接口做巡检」「把交易模块没覆盖的接口补上用例」「昨天失败的用例重跑一遍」，AI 先出任务计划、确认后执行。
        </p>
        <div v-for="m in messages" :key="m.id" class="msg" :class="m.role">
          <div class="bubble">
            <UBadge size="sm" :color="{ user: 'primary', assistant: 'success', system: 'neutral' }[m.role]">
              {{ { user: '我', assistant: 'AI', system: '系统' }[m.role] }}{{ m.model_name ? ' · ' + m.model_name : '' }}
            </UBadge>
            <UBadge v-if="m.optimistic" size="sm" color="neutral" variant="subtle" class="ml-1">已发送，等待处理</UBadge>
            <div class="msg-content">{{ m.content }}</div>
            <div v-if="m.referenced_files?.length" style="margin:4px 0">
              <UBadge color="warning" v-for="f in m.referenced_files" :key="f" size="sm" style="margin-right:4px">@{{ f }}</UBadge>
            </div>
            <UButton v-if="m.role === 'assistant'" color="primary" variant="link" size="xs"
                     :loading="savingKbId === m.id" :disabled="!!savingKbId" @click="saveKnowledge(m)">存入知识库</UButton>
            <UAccordion v-if="m.tool_calls?.length" class="mt-1.5 text-left"
                        :items="[{ label: `工具调用 (${m.tool_calls.length})`, slot: 'tools' }]">
              <template #tools>
                <p v-for="(t, i) in m.tool_calls" :key="i" class="mono">
                  {{ t.tool }}{{ t.input ? '(' + t.input + ')' : '' }} → {{ t.output }}
                </p>
              </template>
            </UAccordion>
            <DraftCard v-if="m.draft_id" :draft-id="m.draft_id" :refresh-key="refreshKey" @changed="reload" />
            <TaskCard v-if="showTaskCard(m)" :key="'task-' + conv.task.id" :task="conv.task"
                      @changed="reload" @send="sendText" />
          </div>
        </div>

        <div v-if="conv?.task && !messages.some(m => m.task_id === conv.task.id)" class="msg assistant">
          <div class="bubble">
            <TaskCard :key="'task-' + conv.task.id" :task="conv.task"
                      @changed="reload" @send="sendText" />
          </div>
        </div>

        <UAlert v-if="!pending && conv?.job?.retryable" color="warning" variant="subtle" class="my-3"
                :title="conv.job.status === 'cancelled' ? '上次生成已停止' : '上次生成失败'"
                :description="conv.job.error || '消息与计划已保留，可重试重新执行'">
          <template #actions>
            <UButton color="warning" variant="solid" size="sm" @click="retryJob">重试</UButton>
          </template>
        </UAlert>
        <div v-if="pending" class="msg assistant" data-testid="generation-progress">
          <div class="bubble progress-bubble">
            <p class="progress-head">
              <UIcon name="i-lucide-loader-circle" class="size-4 spin" />
              <strong>{{ pending.stopping ? '正在停止…' : '正在生成' }}</strong>
              <span class="muted">已等待 {{ pending.elapsed }} 秒，真实模型生成可能要几分钟</span>
              <span class="spacer" />
              <UButton color="error" variant="outline" size="sm" icon="i-lucide-square"
                       :loading="pending.stopping" @click="stopGeneration">停止生成</UButton>
            </p>
            <ol class="progress-steps">
              <li v-for="(step, i) in pending.steps" :key="step"
                  :class="{ done: i < pending.stepIndex, active: i === pending.stepIndex }">
                <UIcon :name="i < pending.stepIndex ? 'i-lucide-circle-check'
                              : i === pending.stepIndex ? 'i-lucide-loader-circle' : 'i-lucide-circle'"
                       class="size-4" :class="{ spin: i === pending.stepIndex }" />
                {{ step }}
              </li>
            </ol>
            <p v-if="pending.detail" class="mt-2 text-sm text-[#0e6b5c]">{{ pending.detail }}</p>
            <p class="muted progress-note">进度按后端真实事件推进（需求落盘/计划卡/草案消息）；停止后已落盘内容保留。</p>
          </div>
        </div>

        <div v-if="!pending && conv?.stage === 'awaiting_plan_confirm' && conv.pending_plan && conv?.job?.retryable && conv.job.kind === 'confirm_plan' && !showPlanAfterFail"
             class="my-2">
          <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-chevron-down"
                   @click="showPlanAfterFail = true">展开原计划卡（如需修改回答或需求点后再确认）</UButton>
        </div>
        <UCard v-if="conv?.stage === 'awaiting_plan_confirm' && conv.pending_plan && !(pending && pending.kind === 'confirm') && (!(conv?.job?.retryable && conv.job.kind === 'confirm_plan') || showPlanAfterFail)" class="plan-card">
          <template #header>
            <strong>{{ conv.pending_plan.review ? '需求评审 + 生成计划（待确认）' : '生成计划（待确认）' }}</strong>
            <UBadge v-if="conv.pending_plan.review" size="sm" color="warning" class="ml-2">
              {{ conv.pending_plan.review.ai_mode === 'mock' ? 'mock 规则评审' : 'AI 评审' }}
            </UBadge>
          </template>
          <p>{{ conv.pending_plan.summary }}</p>
          <template v-if="conv.pending_plan.review?.findings?.length">
            <p class="review-title">评审发现（完整性 / 一致性 / 可测性 / 风险）</p>
            <div v-for="f in conv.pending_plan.review.findings" :key="f.id" class="finding-row">
              <UBadge size="sm" :color="sevColor(f.severity)">{{ catLabel(f.category) }} · {{ sevLabel(f.severity) }}</UBadge>
              <span><b>{{ f.title }}</b><span v-if="f.detail"> — {{ f.detail }}</span>
                <span v-if="f.evidence" class="muted">（出处：{{ f.evidence }}）</span></span>
            </div>
          </template>
          <template v-if="conv.pending_plan.review?.questions?.length">
            <p class="review-title">疑问清单（高严重项须人工确认口径或显式标「待业务确认」；仅人工确认的回答沉淀进知识库）</p>
            <div v-for="q in conv.pending_plan.review.questions" :key="q.id" class="question-box"
                 :class="{ blocking: q.severity === 'high' && qStatus(q) === 'pending' }">
              <p style="margin:4px 0">
                <UBadge size="sm" :color="sevColor(q.severity)">{{ q.id }} · {{ catLabel(q.category) }} · {{ sevLabel(q.severity) }}</UBadge>
                <UBadge size="sm" :color="qStatus(q) === 'answered' ? 'success' : qStatus(q) === 'deferred' ? 'warning' : 'neutral'" class="ml-1">
                  {{ { pending: '待人工确认', answered: '已人工确认', default_accepted: '暂按参考（待确认）', deferred: '待业务确认（TBD）' }[qStatus(q)] }}
                </UBadge>
              </p>
              <p style="margin:4px 0"><b>{{ q.question }}</b></p>
              <p v-if="q.why" class="muted" style="margin:4px 0">为什么重要：{{ q.why }}</p>
              <p v-if="q.severity !== 'high' && q.suggested_default" class="muted" style="margin:4px 0">参考思路（仅供辅助，请核对修改）：{{ q.suggested_default }}</p>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <div style="flex:1;min-width:min(200px,100%)">
                  <UInput v-model="answers[q.id]"
                          :placeholder="q.severity === 'high' ? '请输入业务/产品确认后的口径（高严重项须人工确认）' : '填写确认后的口径（确认生成时写回需求文档并沉淀知识）'"
                          class="w-full"
                          @update:model-value="answerStatus[q.id] = 'answered'" />
                </div>
                <template v-if="qStatus(q) === 'pending'">
                  <UButton v-if="q.severity !== 'high' && q.suggested_default" color="neutral" variant="outline" size="sm"
                           @click="fillReference(q)">填入参考</UButton>
                  <UButton color="warning" variant="outline" size="sm" @click="deferQuestion(q)">待业务确认</UButton>
                </template>
              </div>
            </div>
            <UAlert v-if="blockingCount" color="error" variant="subtle" class="mt-2"
                    :title="`还有 ${blockingCount} 条高严重程度疑问未回答，确认生成将被阻断`" />
          </template>
          <template v-if="planPoints.length || conv.pending_plan.review">
            <p class="review-title">需求点（拆点可增删改，确认后落盘 RP-xxxx，功能用例按点分组生成）</p>
            <div v-for="(r, i) in planPoints" :key="r.key || i" class="question-box">
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                <UBadge size="sm" color="primary">{{ r.id || (String(r.key || '').length > 6 ? '新增点' : r.key) || ('P' + (i + 1)) }}</UBadge>
                <div style="flex:1;min-width:180px">
                  <UInput v-model="r.title" placeholder="需求点标题" class="w-full" />
                </div>
                <UButton color="error" variant="outline" size="sm" @click="planPoints.splice(i, 1)">删点</UButton>
              </div>
              <UTextarea v-model="r.rule" :rows="2" class="w-full mt-2" placeholder="业务规则摘要" />
              <UInput v-model="r.boundary" class="w-full mt-2" placeholder="边界/异常（可空）" />
              <p v-if="r.source_excerpt" class="muted" style="margin:4px 0">来源段落：{{ r.source_excerpt }}</p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                       @click="planPoints.push({ key: 'P' + Date.now(), title: '', rule: '', boundary: '', source_excerpt: '' })">
                途中补充需求点</UButton>
              <UButton color="neutral" variant="outline" size="sm" @click="savePlanEdits(false)">保存回答与需求点</UButton>
            </div>
          </template>
          <p class="review-title">生成计划</p>
          <ul><li v-for="i in conv.pending_plan.items" :key="i">{{ i }}</li></ul>
          <p v-if="conv.pending_plan.apis?.length">接口：{{ conv.pending_plan.apis.join('、') }}</p>
          <p v-if="!conv.pending_plan.review && conv.pending_plan.clarifications?.length" class="warn-text">
            待确认：{{ conv.pending_plan.clarifications.join('；') }}
          </p>
          <div v-for="c in conv.pending_plan.conflicts || []" :key="c.id" class="conflict-box">
            <p style="margin:4px 0"><b>口径冲突待裁决：{{ c.topic }}</b></p>
            <p style="margin:4px 0">新口径：{{ c.new_claim }}（{{ c.new_source }}）</p>
            <p style="margin:4px 0">旧口径：{{ c.existing_claim }}（{{ c.existing_source }}）</p>
            <div style="display:flex;gap:8px">
              <UInput v-model="rulings[c.id]" placeholder="裁决结论" style="flex:1" />
              <UButton color="warning" variant="solid" :loading="rulingId === c.id" :disabled="!!rulingId" @click="ruleConflict(c)">裁决生成知识草案</UButton>
            </div>
          </div>
          <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
            <UButton color="primary" variant="solid" :loading="busy" :disabled="!!blockingCount"
                     :title="blockingCount ? '先回答高严重疑问，或点「带疑问继续」' : ''"
                     @click="confirmPlan(false)">确认生成草案{{ blockingCount ? `（${blockingCount} 条高严重未答）` : '' }}</UButton>
            <UButton v-if="blockingCount" color="warning" variant="outline" :loading="busy"
                     @click="confirmPlan(true)">带疑问继续（留痕）</UButton>
            <UButton color="neutral" variant="outline" :loading="cancellingPlan" :disabled="busy || cancellingPlan" @click="cancel">取消计划</UButton>
          </div>
        </UCard>
      </div>

      <div v-if="referencedFiles.length" class="ref-tags">
        <UBadge color="warning" v-for="f in referencedFiles" :key="f" :title="f">
          <span class="ref-tag-text">@{{ f }}</span>
          <UButton color="warning" variant="link" size="xs" icon="i-lucide-x" class="p-0"
                   aria-label="移除引用" @click="referencedFiles = referencedFiles.filter(x => x !== f)" />
        </UBadge>
      </div>
      <div v-if="suggestOpen" class="suggestions">
        <p v-if="suggestLoading" class="suggestion muted">正在找可引用文件…</p>
        <p v-else-if="!suggestions.length" class="suggestion muted">没有可引用的文件（需求/需求点/功能用例/知识）</p>
        <div v-for="(sug, idx) in suggestions" :key="sug.file_path" class="suggestion"
             :class="{ active: idx === suggestIdx }" @mouseenter="suggestIdx = idx" @click="pickSuggestion(sug)">
          <UBadge size="sm">
            {{ { requirement: '需求', requirement_point: '需求点', functional_case: '功能用例', knowledge: '知识' }[sug.type] }}</UBadge>
          {{ sug.title }}
        </div>
      </div>
      <div class="composer">
        <input ref="fileInput" type="file" accept=".docx,.md,.txt" class="hidden"
               @change="(e) => { upload(e.target.files[0]); e.target.value = '' }" />
        <UButton color="neutral" variant="outline" icon="i-lucide-upload" :disabled="busy" title="支持 .docx / .md / .txt" @click="fileInput.click()">上传需求</UButton>
        <div style="flex:1;min-width:0"><UTextarea ref="composerInput" class="w-full" v-model="input" :rows="3" :disabled="busy" :placeholder="busy ? '生成中，输入区已锁定；点「停止生成」后可再编辑发送' : '粘贴需求 / 生成指令 / 一句话任务（如：对所有 GET 接口做巡检）/ 修改意见；输入 @ 引用文件（Enter 发送）'" @update:model-value="onInput" @keydown="onComposerKeydown" /></div>
        <UButton v-if="busy" color="error" variant="solid" icon="i-lucide-square" :loading="pending?.stopping" @click="stopGeneration">停止生成</UButton>
        <UButton v-else color="primary" variant="solid" @click="send">发送</UButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
import TaskCard from './TaskCard.vue'
const props = defineProps({ pid: Number })
const route = useRoute()
const conversations = ref([]), conv = ref(null), messages = ref([]), cid = ref(null)
const input = ref(route.query.prefill || ''), busy = ref(false), aiMode = ref('')
const autoConfirm = ref(false), refreshKey = ref(0), scrollBox = ref(null)
const referencedFiles = ref([]), suggestions = ref([]), rulings = ref({}), fileInput = ref(null)
const suggestOpen = ref(false), suggestLoading = ref(false), suggestIdx = ref(0), composerInput = ref(null)
const savingKbId = ref(null), rulingId = ref(null), cancellingPlan = ref(false)
const answers = ref({}), answerStatus = ref({}), planPoints = ref([])
const pendingDrafts = ref(0), adoptingAll = ref(false), showRpConvs = ref(false), showPlanAfterFail = ref(false), creatingConv = ref(false)
let openSeq = 0
// 生成中状态：乐观消息 + 阶段进度（轮询后端真实事件推进）+ 停止生成
const pending = ref(null)
let pendingTimers = []
// 主对话（后端置顶标记）与普通会话在前；逐需求点补齐的会话折叠分组，不淹没主对话
const mainConversations = computed(() => conversations.value.filter(c => c.kind !== 'rp'))
const rpConversations = computed(() => conversations.value.filter(c => c.kind === 'rp'))
async function loadPending() {
  if (!cid.value) { pendingDrafts.value = 0; return }
  const all = await api.drafts(props.pid, '', 'pending')
  pendingDrafts.value = all.filter(d => d.conversation_id === cid.value).length
}
async function adoptAll() {
  if (adoptingAll.value) return
  try {
    await confirm(`确认全部采纳当前对话中 ${pendingDrafts.value} 条待采纳草案并落盘到 Git？（含 Warning 项将一并确认）`, '全部采纳')
  } catch { return }
  adoptingAll.value = true
  try {
    const r = await api.adoptAllDrafts(cid.value)
    if (r.failed_count) message.warning(
      `全部采纳：成功 ${r.adopted_count} 条，失败 ${r.failed_count} 条（${r.failed.map(f => f.target_asset_id).join('、')}，详情见对话）`)
    else message.success(`全部采纳完成：${r.adopted_count} 条已落盘`)
    await reload()
  } catch (e) { message.error(errText(e)) }
  adoptingAll.value = false
}

async function loadList() {
  conversations.value = await api.conversations(props.pid)
  aiMode.value = (await api.health()).ai_mode
}
function stepsForJobKind(jobKind) {
  if (jobKind === 'confirm_plan') return ['澄清记录写回需求文档', '需求点落盘', '生成用例草案', '门禁与审稿']
  if (jobKind === 'rp_generate_draft') return ['加载需求点上下文', '生成功能用例草案', '门禁与审稿', '草案待采纳']
  return ['发送消息', '需求落盘 / 上下文组装', '需求评审与计划生成', '计划卡待确认']
}
async function open(id) {
  const seq = ++openSeq
  cid.value = id
  showPlanAfterFail.value = false
  if (conversations.value.find(c => c.id === id)?.kind === 'rp') showRpConvs.value = true
  localStorage.setItem(`qa-conv-${props.pid}`, String(id))
  const data = await api.conversation(id)
  if (seq !== openSeq) return  // 慢响应不覆盖用户刚切换/新建的对话
  conv.value = data
  messages.value = conv.value.messages
  autoConfirm.value = conv.value.auto_confirm_plan
  answers.value = {}; answerStatus.value = {}
  planPoints.value = JSON.parse(JSON.stringify(conv.value.pending_plan?.requirement_points || []))
  for (const q of conv.value.pending_plan?.review?.questions || []) {
    if (q.answer) answers.value[q.id] = q.answer
    if (q.status && q.status !== 'pending') answerStatus.value[q.id] = q.status
  }
  scroll()
  loadPending()
  if (conv.value?.job?.status === 'running' && !busy.value) {
    busy.value = true
    const jKind = conv.value.job.kind
    const kind = jKind === 'confirm_plan' ? 'confirm' : jKind === 'rp_generate_draft' ? 'rp_draft' : 'send'
    startPending(kind, stepsForJobKind(jKind))
    if (pending.value) {
      pending.value.elapsed = Math.floor((conv.value.job.elapsed_ms || 0) / 1000)
      if (conv.value.job.progress) {
        pending.value.stepIndex = Math.min(conv.value.job.progress.step_index ?? 0, pending.value.steps.length - 1)
        pending.value.detail = conv.value.job.progress.detail || ''
      }
    }
    waitForJob({ job: conv.value.job })
      .then(() => reload())
      .catch(() => {})
      .finally(() => { endPending(); busy.value = false })
  }
}
async function reload() {
  refreshKey.value++
  await loadList()
  if (cid.value) await open(cid.value)
}
async function newConv() {
  if (creatingConv.value || busy.value) return
  creatingConv.value = true
  try {
    const c = await api.createConversation({ project_id: props.pid, title: '对话 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false }) })
    await loadList(); await open(c.id)
  } finally { creatingConv.value = false }
}
async function toggleAuto(v) {
  if (cid.value) conv.value = await api.patchConversation(cid.value, { auto_confirm_plan: v })
}
function stageLabel(stage) {
  return { idle: '空闲', awaiting_plan_confirm: '待确认计划', reviewing_draft: '草案评审中',
           awaiting_task_confirm: '任务待确认', task_running: '任务运行中' }[stage] || stage
}
// 任务卡挂在该任务最后一条消息下（计划消息→运行进度→完成汇总同一张卡推进）
const lastTaskMsgId = computed(() => {
  if (!conv.value?.task) return null
  const ms = messages.value.filter(m => m.task_id === conv.value.task.id)
  return ms.length ? ms[ms.length - 1].id : null
})
function showTaskCard(m) {
  return !!conv.value?.task && m.task_id === conv.value.task.id && m.id === lastTaskMsgId.value
}
async function sendText(text) { input.value = text; await send() }
function stepsFor(text) {
  return (text.length > 60 || /需求|功能用例|接口用例/.test(text))
    ? ['发送消息', '需求落盘 / 上下文组装', '需求评审与计划生成', '计划卡待确认']
    : ['发送消息', 'AI 处理中', '结果返回']
}
function startPending(kind, steps) {
  stopPendingTimers()
  pending.value = { kind, steps, stepIndex: 1, elapsed: 0, stopping: false,
                    startedAt: Date.now(),
                    baseMsgId: Math.max(0, ...messages.value.filter(m => typeof m.id === 'number').map(m => m.id)) }
  pendingTimers = [
    setInterval(() => { if (pending.value) pending.value.elapsed =
      Math.floor((Date.now() - pending.value.startedAt) / 1000) }, 1000),
    setInterval(pollProgress, 2500),
  ]
}
function stopPendingTimers() { pendingTimers.forEach(clearInterval); pendingTimers = [] }
function endPending() { stopPendingTimers(); pending.value = null }
// 轮询对话：新落盘消息（需求已落盘/澄清写回/需求点落盘/草案）与 stage 是真实进度事件；
// 只合并消息与状态，不覆盖计划卡上正在编辑的回答/需求点
async function pollProgress() {
  if (!pending.value || !cid.value) return
  try {
    const fresh = await api.conversation(cid.value)
    if (!pending.value) return
    const optimistic = messages.value.filter(m => m.optimistic)
    messages.value = fresh.messages
    for (const m of optimistic) {
      if (!fresh.messages.some(x => x.role === 'user' && x.id > pending.value.baseMsgId
                                    && x.content === m.content)) messages.value.push(m)
    }
    if (conv.value) { conv.value.stage = fresh.stage; conv.value.task = fresh.task; conv.value.job = fresh.job }
    const freshMsgs = fresh.messages.filter(m => m.id > pending.value.baseMsgId)
    const has = (re) => freshMsgs.some(m => re.test(m.content || ''))
    let idx = pending.value.stepIndex
    if (fresh.job?.progress) {
      if (typeof fresh.job.progress.step_index === 'number') idx = Math.max(idx, fresh.job.progress.step_index)
      if (fresh.job.progress.detail) pending.value.detail = fresh.job.progress.detail
    }
    if (pending.value.kind === 'confirm') {
      if (has(/澄清记录已写回/)) idx = Math.max(idx, 1)
      if (has(/需求点已落盘/)) idx = Math.max(idx, 2)
      if (freshMsgs.some(m => m.draft_id)) idx = Math.max(idx, 3)
    } else if (pending.value.kind === 'rp_draft') {
      if (freshMsgs.some(m => m.draft_id)) idx = pending.value.steps.length - 1
    } else {
      if (has(/需求已落盘/)) idx = Math.max(idx, 2)
      if (fresh.stage === 'awaiting_plan_confirm' || fresh.stage === 'reviewing_draft'
          || freshMsgs.some(m => m.role === 'assistant')) idx = pending.value.steps.length - 1
    }
    pending.value.stepIndex = Math.min(idx, pending.value.steps.length - 1)
    scroll()
  } catch { /* 轮询失败不打断生成，下一轮再试 */ }
}
async function stopGeneration() {
  if (!pending.value || pending.value.stopping || !cid.value) return
  pending.value.stopping = true
  try {
    const r = await api.cancelGeneration(cid.value)
    if (!r.cancelled) {
      message.info(r.message || '当前没有正在生成的内容')
      if (pending.value) pending.value.stopping = false
    }
  } catch (e) {
    message.error('停止失败：' + errText(e))
    if (pending.value) pending.value.stopping = false
  }
}
// 后端异步 job：send/confirm 立即 202 返回，轮询到 job 终态才解锁输入区；
// 旧同步后端无 job 字段时直接返回（兼容）
async function waitForJob(initial) {
  let job = initial?.job || initial?.conversation?.job
  while (job?.status === 'running') {
    await new Promise(r => setTimeout(r, 1500))
    await pollProgress()
    job = conv.value?.job
    if (!job) {  // 轮询没拿到 job 时直查一次
      const fresh = await api.conversation(cid.value).catch(() => null)
      job = fresh?.job
      if (!fresh) break
    }
  }
  return job
}
async function retryJob() {
  if (busy.value || !cid.value) return
  busy.value = true
  const jKind = conv.value?.job?.kind
  const kind = jKind === 'confirm_plan' ? 'confirm' : jKind === 'rp_generate_draft' ? 'rp_draft' : 'send'
  startPending(kind, stepsForJobKind(jKind))
  try {
    const r = await api.retryJob(cid.value)
    await waitForJob(r)
    await reload()
  } catch (e) { message.error(errText(e)); await reload().catch(() => {}) }
  finally { endPending(); busy.value = false }
}
async function send() {
  if (busy.value || !input.value.trim()) return  // 生成中 Enter 连发守卫
  if (!cid.value) await newConv()
  const text = input.value.trim(), refs = [...referencedFiles.value]
  // 乐观渲染：用户消息立即上屏，输入区清空并锁定，失败时把原文放回输入框
  messages.value.push({ id: 'tmp-' + Date.now(), role: 'user', content: text,
                        referenced_files: refs, optimistic: true })
  input.value = ''; referencedFiles.value = []; suggestions.value = []; suggestOpen.value = false
  busy.value = true
  startPending('send', stepsFor(text))
  scroll()
  try {
    const r = await api.sendMessage(cid.value, text, refs)
    const job = await waitForJob(r)
    if (r?.cancelled || job?.status === 'cancelled') message.info('已停止生成，已落盘内容保留，可点重试')
    await reload()
  } catch (e) {
    message.error(errText(e))
    input.value = text; referencedFiles.value = refs
    messages.value = messages.value.filter(m => !m.optimistic)
  } finally { endPending(); busy.value = false }
}
const blockingCount = computed(() =>
  (conv.value?.pending_plan?.review?.questions || [])
    .filter(q => q.severity === 'high' && qStatus(q) === 'pending').length)
function catLabel(c) {
  return { completeness: '完整性', consistency: '一致性', testability: '可测性', risk: '风险' }[c] || c
}
function sevLabel(s) { return { high: '高', medium: '中', low: '低' }[s] || s }
function sevColor(s) { return { high: 'error', medium: 'warning', low: 'neutral' }[s] || 'neutral' }
function qStatus(q) {
  if (answerStatus.value[q.id]) return answerStatus.value[q.id]
  if ((answers.value[q.id] || '').trim()) return 'answered'
  return q.status || 'pending'
}
function collectAnswers() {
  return (conv.value?.pending_plan?.review?.questions || []).map(q => ({
    id: q.id, answer: answers.value[q.id] || '', status: qStatus(q),
  })).filter(a => a.status !== 'pending')
}
function fillReference(q) {
  // 仅把中/低严重度参考思路填入输入框供人工核对修改，不一键自动采纳高严重项
  answers.value[q.id] = q.suggested_default
  answerStatus.value[q.id] = 'answered'
}
async function deferQuestion(q) {
  answerStatus.value[q.id] = 'deferred'
  try { await api.savePlanAnswers(cid.value, collectAnswers(), planPoints.value) } catch (e) { message.error(errText(e)) }
}
async function savePlanEdits(silent = false) {
  try {
    await api.savePlanAnswers(cid.value, collectAnswers(), planPoints.value)
    if (!silent) message.success('回答与需求点已保存')
  } catch (e) { message.error(errText(e)) }
}
let autosaveTimer = null
watch([planPoints, answers, answerStatus], () => {
  if (!conv.value?.pending_plan?.review) return
  clearTimeout(autosaveTimer)
  autosaveTimer = setTimeout(() => savePlanEdits(true), 800)
}, { deep: true })
async function confirmPlan(force) {
  if (busy.value) return
  busy.value = true
  startPending('confirm', ['澄清记录写回需求文档', '需求点落盘', '生成用例草案', '门禁与审稿'])
  scroll()
  try {
    const r = await api.confirmPlan(cid.value, { answers: collectAnswers(), force: !!force, requirement_points: planPoints.value })
    const job = await waitForJob(r)
    if (r?.cancelled || job?.status === 'cancelled') message.info('已停止生成，计划保留可重试')
    await reload()
  } catch (e) { message.error(errText(e)); await reload().catch(() => {}) }
  finally { endPending(); busy.value = false }
}
async function cancel() {
  if (cancellingPlan.value) return
  try {
    await confirm('确认取消当前待确认计划？已填写的疑问回答与需求点编辑将被放弃。', '取消计划')
  } catch { return }
  cancellingPlan.value = true
  try { await api.cancelPlan(cid.value); message.info('计划已取消'); await reload() }
  catch (e) { message.error(errText(e)) }
  finally { cancellingPlan.value = false }
}
async function upload(file) {
  if (!file || busy.value) return
  if (!/\.(docx|md|txt)$/i.test(file.name)) {
    message.error('只支持 .docx / .md / .txt 需求文档'); return
  }
  busy.value = true
  startPending('upload', ['上传需求文档', '需求落盘', '需求评审与计划生成', '计划卡待确认'])
  try {
    const r = await api.uploadRequirement(props.pid, file)
    message.success(`需求已落盘 ${r.file_path}`)
    if (pending.value) pending.value.stepIndex = 2
    endPending(); busy.value = false
    input.value = `根据需求文件 ${r.file_path} 生成功能用例`
    await send()
  } catch (e) { message.error(errText(e)); endPending(); busy.value = false }
}
let suggestSeq = 0
async function fetchSuggestions(q) {
  const seq = ++suggestSeq
  suggestOpen.value = true; suggestLoading.value = true
  try {
    const rows = await api.assetSuggest(props.pid, q)
    if (seq === suggestSeq) { suggestions.value = rows; suggestIdx.value = 0 }  // 慢响应不覆盖新查询
  } catch { if (seq === suggestSeq) { suggestions.value = []; suggestIdx.value = 0 } }
  if (seq === suggestSeq) suggestLoading.value = false
}
function onComposerKeydown(e) {
  if (suggestOpen.value && suggestions.value.length) {
    if (e.key === 'ArrowDown') { e.preventDefault(); suggestIdx.value = (suggestIdx.value + 1) % suggestions.value.length; return }
    if (e.key === 'ArrowUp') { e.preventDefault(); suggestIdx.value = (suggestIdx.value - 1 + suggestions.value.length) % suggestions.value.length; return }
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); pickSuggestion(suggestions.value[suggestIdx.value] || suggestions.value[0]); return }
  }
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && !e.isComposing) {
    e.preventDefault(); send(); return
  }
  // 单敲 @ 立即弹候选（字符还没进输入框，先按空查询拉全量候选）
  if (e.key === '@') fetchSuggestions('')
  else if (e.key === 'Escape') { suggestOpen.value = false; suggestions.value = [] }
}
async function onInput(v) {
  const m = /@([^\s@]*)$/.exec(v || '')
  if (m) fetchSuggestions(m[1])
  else { suggestSeq++; suggestOpen.value = false; suggestions.value = [] }
}
function pickSuggestion(sug) {
  if (!referencedFiles.value.includes(sug.file_path)) referencedFiles.value.push(sug.file_path)
  input.value = input.value.replace(/@[^\s@]*$/, '')
  suggestions.value = []; suggestOpen.value = false
  composerInput.value?.textareaRef?.focus?.() || composerInput.value?.$el?.querySelector?.('textarea')?.focus()
}
async function saveKnowledge(m) {
  if (!cid.value || savingKbId.value) return
  savingKbId.value = m.id
  try {
    await api.saveKnowledgeFromChat(cid.value, { content: m.content, message_id: m.id })
    message.success('知识草案已生成，采纳后落入知识库')
    await reload()
  } catch (e) { message.error(errText(e)) }
  finally { savingKbId.value = null }
}
async function ruleConflict(c) {
  if (rulingId.value) return
  if (!rulings.value[c.id]) return message.warning('先写裁决结论')
  rulingId.value = c.id
  try {
    await api.ruleConflict(c.id, rulings.value[c.id])
    message.success('裁决草案已生成，采纳后旧条目 deprecated')
    await reload()
  } catch (e) { message.error(errText(e)) }
  finally { rulingId.value = null }
}
function scroll() { nextTick(() => { if (scrollBox.value) scrollBox.value.scrollTop = scrollBox.value.scrollHeight }) }
onUnmounted(endPending)
onMounted(async () => {
  if (!props.pid) return
  await loadList()
  if (cid.value) return  // 加载期间用户已手动新建/切换对话，不再覆盖
  const queryCid = Number(route.query.cid)
  const saved = Number(localStorage.getItem(`qa-conv-${props.pid}`))
  // 优先响应显式跳转参数（如需求点一键生成草案跳入对应会话），否则默认打开主对话
  const target = (queryCid && conversations.value.find(c => c.id === queryCid))
    || conversations.value.find(c => c.id === saved)
    || conversations.value.find(c => c.is_main) || conversations.value[0]
  if (target?.kind === 'rp') showRpConvs.value = true
  if (target) await open(target.id)
  if (route.query.prefill && route.query.autosend) await send()  // 报告页 AI 分析跳对话自动发送
})
</script>

<style scoped>
.chat-layout { display: flex; gap: 24px; height: calc(100vh - 264px); min-height: 480px; }
.conv-list { width: 238px; flex: none; overflow: auto; padding-right: 4px; }
.conv-item { padding: 16px; cursor: pointer; border-radius: 16px; margin-bottom: 8px;
  background: #fff; border: 1px solid #e8e8ed; }
.conv-item:hover { border-color: #d2d2d7; }
.conv-item.active { background: #f5f5f7; border-color: #0e6b5c; }
.conv-title { margin-bottom: 6px; word-break: break-all; }
.conv-item-sub { padding: 12px 16px; }
.conv-group-toggle {
  display: flex; align-items: center; gap: 6px; width: 100%;
  padding: 10px 4px; margin-bottom: 8px; cursor: pointer;
  background: none; border: 0; font-size: 13.5px; font-weight: 600; color: #3a3a3c;
  text-align: left;
}
.conv-group-toggle:hover { color: #0e6b5c; }
.chat-main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.messages { flex: 1; overflow: auto; padding-right: 6px; padding-bottom: 8px; }
.ref-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; flex: none; }
.ref-tag-text { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.msg { display: flex; margin: 12px 0; }
.msg.user { justify-content: flex-end; }
.msg-content { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0; }
.bubble { min-width: 0; max-width: min(860px, 92%); background: #fff; border: 1px solid #e8e8ed;
  border-radius: 16px; padding: 20px 24px; }
.msg.user .bubble { background: #f5f5f7; border-color: #e8e8ed; border-bottom-right-radius: 4px; }
.msg.assistant .bubble { border-bottom-left-radius: 4px; }
.plan-card { border: 1px solid #e8e8ed; border-left: 2px solid #b25e09; border-radius: 16px; }
.conflict-box { border: 1px solid #ececf0; border-radius: 10px; padding: 16px; margin: 8px 0; }
.review-title { font-weight: 600; margin: 14px 0 6px; }
.finding-row { display: flex; gap: 8px; align-items: flex-start; margin: 6px 0; flex-wrap: wrap; }
.question-box { border: 1px solid #e8e8ed; border-radius: 16px; padding: 16px 20px; margin: 12px 0; background: #ffffff; }
.question-box.blocking { border-color: #e3a08f; border-left: 2px solid #c2410c; }
.suggestions { border: 1px solid #e8e8ed; border-radius: 16px; background: #fff;
  margin-top: 8px; max-height: 180px; overflow: auto; flex: none; }
.suggestion { padding: 8px 12px; cursor: pointer; }
.suggestion:hover, .suggestion.active { background: #f5f5f7; }
.composer { display: flex; gap: 8px; margin-top: 12px; flex: none; padding: 16px; background: #fff; border: 1px solid #e8e8ed; border-radius: 16px; align-items: flex-end; }
.conv-item.locked { opacity: .55; cursor: not-allowed; }
.progress-bubble { min-width: min(520px, 92%); }
.progress-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0; }
.progress-steps { list-style: none; margin: 12px 0 4px; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.progress-steps li { display: flex; align-items: center; gap: 8px; color: #86868b; font-size: 14px; }
.progress-steps li.done { color: #0e6b5c; }
.progress-steps li.active { color: #111111; font-weight: 600; }
.progress-note { margin: 8px 0 0; font-size: 12.5px; }
.spin { animation: qa-spin 1s linear infinite; }
@keyframes qa-spin { to { transform: rotate(360deg); } }
@media (max-width: 820px) {
  .chat-layout { flex-direction: column; height: auto; gap: 12px; }
  .conv-list { width: auto; max-height: 180px; }
  .conv-item { padding: 10px 12px; }
  .mock-alert { display: none; }  /* 页眉已有「本地规则模型」，移动端不重复占版面 */
  .messages { min-height: 240px; }
  .bubble { max-width: 100%; padding: 14px 16px; }
  .question-box { padding: 12px 14px; }
  .composer { position: sticky; bottom: 8px; z-index: 30; margin-top: 12px; padding: 10px; }
  .composer :deep(textarea) { min-height: 44px; height: auto; max-height: 120px; padding: 10px 12px; line-height: 1.45; }
}
</style>
