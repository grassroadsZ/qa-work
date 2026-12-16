<template>
  <UCard v-if="draft" class="draft-card">
    <template #header>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <strong>{{ draft.target_asset_id }} {{ draft.payload.title }}</strong>
        <UBadge size="sm">{{ { functional_case: '功能用例', api_case: '接口用例', custom_function: '自定义函数', knowledge: '知识条目' }[draft.kind] || draft.kind }}</UBadge>
        <UBadge size="sm" :color="draft.gate_result.passed ? 'success' : 'error'">
          门禁{{ draft.gate_result.passed ? '通过' : draft.gate_result.errors.length + ' 项 Error' }}
        </UBadge>
        <UBadge color="warning" v-if="draft.gate_result.warnings?.length" size="sm">
          {{ draft.gate_result.warnings.length }} 项 Warning
        </UBadge>
        <UBadge size="sm" :color="draft.review_status === 'failed' ? 'error' : 'neutral'">
          审稿 {{ { done: '完成', failed: '失败（不阻塞）', pending: '待审' }[draft.review_status] }}
        </UBadge>
        <UBadge size="sm">{{ draft.model_name }}</UBadge>
        <span style="flex:1" />
        <USelect v-if="draft.versions?.length > 1" v-model="selectedId" size="sm"
                  style="width:140px" :items="versionOptions" @update:model-value="load" />
        <UBadge size="sm" :color="{ pending: 'warning', adopted: 'success', discarded: 'neutral', superseded: 'neutral' }[draft.status]">
          {{ { pending: '待采纳', adopted: '已采纳', discarded: '已弃用', superseded: '已被新版替代' }[draft.status] }}
        </UBadge>
      </div>
    </template>

    <UTabs :items="tabItems" size="sm" variant="link">
      <template #content>
        <template v-if="!editing">
          <template v-if="draft.kind === 'knowledge'">
            <p>
              <UBadge size="sm">{{ draft.payload.source_type }}</UBadge>
              <span class="muted" style="margin-left:6px">出处 {{ draft.payload.source_ref || '-' }} ·
                生效 {{ draft.payload.effective_date }} · 状态 {{ draft.payload.status }}
                <template v-if="draft.payload.supersedes?.length">
                  · 取代 {{ draft.payload.supersedes.join(', ') }}</template></span>
            </p>
            <pre class="mono">{{ draft.payload.content }}</pre>
          </template>
          <template v-else-if="draft.kind === 'functional_case'">
            <p><b>前置条件</b></p>
            <ol><li v-for="p in draft.payload.preconditions" :key="p">{{ p }}</li></ol>
            <p><b>操作步骤</b></p>
            <ol><li v-for="s in draft.payload.steps" :key="s">{{ s }}</li></ol>
            <p><b>验证点</b></p>
            <p v-for="vp in draft.payload.verification_points" :key="vp.id"><b>{{ vp.id }}</b>：{{ vp.expect }}</p>
          </template>
          <template v-else-if="draft.kind === 'api_case'">
            <div class="flex items-center gap-2 mb-2">
              <UButton size="xs" :color="apiView === 'steps' ? 'primary' : 'neutral'"
                       :variant="apiView === 'steps' ? 'solid' : 'outline'"
                       @click="apiView = 'steps'">步骤视图</UButton>
              <UButton size="xs" :color="apiView === 'yaml' ? 'primary' : 'neutral'"
                       :variant="apiView === 'yaml' ? 'solid' : 'outline'"
                       @click="apiView = 'yaml'">原始 YAML</UButton>
            </div>
            <ApiSteps v-if="apiView === 'steps'" :payload="draft.payload" />
            <pre v-else class="mono">{{ draft.payload_text }}</pre>
          </template>
          <pre v-else class="mono">{{ draft.payload_text }}</pre>
        </template>
        <template v-else-if="draft.kind === 'knowledge'">
          <div class="flex flex-col gap-3">
            <UFormField label="标题"><UInput class="w-full" v-model="form.title" /></UFormField>
            <UFormField label="正文"><UTextarea class="w-full" v-model="form.content" :rows="8" /></UFormField>
            <UFormField label="出处"><UInput class="w-full" v-model="form.source_ref" /></UFormField>
          </div>
        </template>
        <template v-else-if="draft.kind === 'functional_case'">
          <div class="flex flex-col gap-3">
            <UFormField label="标题"><UInput class="w-full" v-model="form.title" /></UFormField>
            <UFormField label="前置条件"><UTextarea class="w-full" v-model="form.preconditions" :rows="2" placeholder="每行一条" /></UFormField>
            <UFormField label="操作步骤"><UTextarea class="w-full" v-model="form.steps" :rows="2" placeholder="每行一条" /></UFormField>
            <UFormField label="验证点"><UTextarea class="w-full" v-model="form.verification_points" :rows="3" placeholder="每行一条预期" /></UFormField>
          </div>
        </template>
        <UTextarea v-else v-model="yamlText" :rows="18" class="mono" />
      </template>
      <template #gates>
        <UAlert v-if="draft.gate_result.passed && !draft.gate_result.warnings?.length" color="success" title="G1-G11 全部通过" variant="subtle" />
        <p v-for="(i, idx) in draft.gate_result.items" :key="idx">
          <UBadge size="sm" :color="i.level === 'error' ? 'error' : 'warning'">{{ i.gate }}</UBadge>
          {{ i.message }}
        </p>
        <template v-if="draft.gate_result.heal_history?.length">
          <p><b>自动自愈记录</b></p>
          <p v-for="h in draft.gate_result.heal_history" :key="h.attempt">
            第 {{ h.attempt }} 次：{{ h.errors_before.join('；') }} → {{ h.errors_after.length ? h.errors_after.join('；') : '已修复' }}
          </p>
        </template>
      </template>
      <template #review>
        <UAlert v-if="draft.review_status === 'failed'" color="error"
                title="审稿失败（重试1次仍失败），不阻塞采纳"
                :description="draft.review_error || '未返回具体失败原因，请查看后端日志'" variant="subtle" />
        <p v-else-if="!draft.findings.length">reviewer 无意见。</p>
        <p v-for="f in draft.findings" :key="f.id">
          <UBadge size="sm">{{ f.category }}</UBadge>
          <b>{{ f.target }}</b>：{{ f.action }}（{{ f.reason }}）
        </p>
      </template>
      <template v-if="draft.diff" #diff>
        <p v-for="(d, idx) in draft.diff.items" :key="idx">
          <UBadge size="sm" :color="{ added: 'success', removed: 'error', changed: 'warning' }[d.type]">{{ d.type }}</UBadge>
          {{ d.path }}：{{ fmtVal(d.before) }} → {{ fmtVal(d.after) }}
        </p>
        <pre class="mono">{{ draft.diff.text_diff }}</pre>
      </template>
    </UTabs>

    <div v-if="draft.status === 'pending'" style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;align-items:center">
      <template v-if="!editing">
        <UButton color="primary" variant="solid" :loading="acting === 'adopt'"
                 :disabled="!draft.gate_result.passed || !!acting" @click="adopt">采纳落盘</UButton>
        <UButton color="neutral" variant="outline" :disabled="!!acting" @click="startEdit">手动编辑</UButton>
        <UButton color="error" variant="soft" :loading="acting === 'discard'" :disabled="!!acting" @click="discard">弃用</UButton>
        <span v-if="!draft.gate_result.passed" class="err-text">门禁 Error 未修复，不可采纳</span>
      </template>
      <template v-else>
        <UButton color="primary" variant="solid" :loading="acting === 'save'" :disabled="!!acting" @click="saveEdit">保存为新版（过门禁+审稿）</UButton>
        <UButton color="neutral" variant="outline" :disabled="!!acting" @click="editing = false">取消</UButton>
      </template>
    </div>
    <p v-if="draft.adopted_commit_hash" class="ok-text">commit {{ draft.adopted_commit_hash.slice(0, 8) }}</p>
  </UCard>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
import ApiSteps from './ApiSteps.vue'
const props = defineProps({ draftId: Number, refreshKey: Number })
// diff 值可读化：字符串原样、数组逐项、对象逐字段，不摆原始 JSON
const fmtVal = (v) => v === undefined || v === null ? '（空）'
  : typeof v === 'string' ? v
  : Array.isArray(v) ? (v.length ? v.map(fmtVal).join('、') : '（空）')
  : typeof v === 'object' ? Object.entries(v).map(([k, x]) => `${k}: ${fmtVal(x)}`).join('；')
  : String(v)
const emit = defineEmits(['changed'])
const draft = ref(null), selectedId = ref(null), editing = ref(false), acting = ref('')
const form = ref({}), yamlText = ref(''), apiView = ref('steps')
const tabItems = computed(() => [
  { label: '内容', slot: 'content' },
  { label: `门禁 (${draft.value?.gate_result.items?.length || 0})`, slot: 'gates' },
  { label: `审稿意见 (${draft.value?.findings.length || 0})`, slot: 'review' },
  ...(draft.value?.diff ? [{ label: '与上一版 diff', slot: 'diff' }] : []),
])
const versionOptions = computed(() =>
  (draft.value?.versions || []).map(v => ({ label: `v${v.version} ${v.status}`, value: v.id })))

async function load(id) {
  draft.value = await api.draft(id || props.draftId)
  selectedId.value = draft.value.id
  editing.value = false
}
watch(() => [props.draftId, props.refreshKey], () => load(), { immediate: true })

function startEdit() {
  const p = draft.value.payload
  form.value = {
    title: p.title, content: p.content || '', source_ref: p.source_ref || '',
    preconditions: (p.preconditions || []).join('\n'),
    steps: (p.steps || []).join('\n'),
    verification_points: (p.verification_points || []).map(v => v.expect).join('\n'),
  }
  yamlText.value = draft.value.payload_text
  editing.value = true
}
async function saveEdit() {
  if (acting.value) return
  acting.value = 'save'
  try {
    let body
    if (draft.value.kind === 'knowledge') {
      body = { payload: { ...draft.value.payload, title: form.value.title,
        content: form.value.content, source_ref: form.value.source_ref } }
    } else if (draft.value.kind === 'functional_case') {
      const lines = s => s.split('\n').map(x => x.trim()).filter(Boolean)
      body = { payload: { ...draft.value.payload, title: form.value.title,
        preconditions: lines(form.value.preconditions), steps: lines(form.value.steps),
        verification_points: lines(form.value.verification_points).map(expect => ({ expect })) } }
    } else body = { yaml_text: yamlText.value }
    const nd = await api.editDraft(draft.value.id, body)
    message.success(`已保存为 v${nd.version}`)
    emit('changed')
  } catch (e) { message.error(errText(e)) }
  finally { acting.value = '' }
}
async function adopt() {
  if (acting.value) return
  try {
    const warnings = draft.value.gate_result.warnings || []
    if (warnings.length) {
      const shown = warnings.slice(0, 2).map(w =>
        w.message.length > 80 ? w.message.slice(0, 80) + '…' : w.message).join('；')
      await confirm(`草案有 ${warnings.length} 项 Warning：${shown}` +
        (warnings.length > 2 ? `；其余 ${warnings.length - 2} 项见草案「门禁」页签` : '') +
        '。确认采纳？', 'Warning 确认')
    }
    acting.value = 'adopt'
    const r = await api.adoptDraft(draft.value.id, true)
    message.success(`已采纳 ${r.file_path}，commit ${r.commit_hash.slice(0, 8)}`)
    emit('changed')
  } catch (e) {
    if (e !== 'cancel') message.error(errText(e))
  } finally { acting.value = '' }
}
async function discard() {
  if (acting.value) return
  try {
    await confirm(`确认弃用草案「${draft.value.target_asset_id} ${draft.value.payload?.title || ''}」？弃用后不会落盘。`, '确认弃用')
  } catch { return }
  acting.value = 'discard'
  try {
    await api.discardDraft(draft.value.id)
    message.success('已弃用')
    emit('changed')
  } catch (e) { message.error(errText(e)) }
  finally { acting.value = '' }
}
</script>

<style scoped>
.draft-card { margin: 16px 0; border: 1px solid #d9d9df; border-left: 2px solid #0e6b5c;
  border-radius: 16px; text-align: left; }
</style>
