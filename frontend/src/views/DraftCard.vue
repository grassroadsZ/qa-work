<template>
  <n-card v-if="draft" size="small" class="draft-card">
    <template #header>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <strong>{{ draft.target_asset_id }} {{ draft.payload.title }}</strong>
        <n-tag size="small" :bordered="false">{{ { functional_case: '功能用例', api_case: '接口用例', custom_function: '自定义函数', knowledge: '知识条目' }[draft.kind] || draft.kind }}</n-tag>
        <n-tag size="small" :bordered="false" :type="draft.gate_result.passed ? 'success' : 'error'">
          门禁{{ draft.gate_result.passed ? '通过' : draft.gate_result.errors.length + ' 项 Error' }}
        </n-tag>
        <n-tag v-if="draft.gate_result.warnings?.length" size="small" type="warning" :bordered="false">
          {{ draft.gate_result.warnings.length }} 项 Warning
        </n-tag>
        <n-tag size="small" :bordered="false" :type="draft.review_status === 'failed' ? 'error' : 'default'">
          审稿 {{ { done: '完成', failed: '失败（不阻塞）', pending: '待审' }[draft.review_status] }}
        </n-tag>
        <n-tag size="small" :bordered="false">{{ draft.model_name }}</n-tag>
        <span style="flex:1" />
        <n-select v-if="draft.versions?.length > 1" v-model:value="selectedId" size="small"
                  style="width:140px" :options="versionOptions" @update:value="load" />
        <n-tag size="small" :bordered="false"
               :type="{ pending: 'warning', adopted: 'success', discarded: 'default', superseded: 'default' }[draft.status]">
          {{ { pending: '待采纳', adopted: '已采纳', discarded: '已弃用', superseded: '已被新版替代' }[draft.status] }}
        </n-tag>
      </div>
    </template>

    <n-tabs type="line" size="small">
      <n-tab-pane name="content" tab="内容">
        <template v-if="!editing">
          <template v-if="draft.kind === 'knowledge'">
            <p>
              <n-tag size="small" :bordered="false">{{ draft.payload.source_type }}</n-tag>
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
          <pre v-else class="mono">{{ draft.payload_text }}</pre>
        </template>
        <template v-else-if="draft.kind === 'knowledge'">
          <n-form label-placement="left" label-width="90">
            <n-form-item label="标题"><n-input v-model:value="form.title" /></n-form-item>
            <n-form-item label="正文"><n-input v-model:value="form.content" type="textarea" :rows="8" /></n-form-item>
            <n-form-item label="出处"><n-input v-model:value="form.source_ref" /></n-form-item>
          </n-form>
        </template>
        <template v-else-if="draft.kind === 'functional_case'">
          <n-form label-placement="left" label-width="90">
            <n-form-item label="标题"><n-input v-model:value="form.title" /></n-form-item>
            <n-form-item label="前置条件"><n-input v-model:value="form.preconditions" type="textarea" :rows="2" placeholder="每行一条" /></n-form-item>
            <n-form-item label="操作步骤"><n-input v-model:value="form.steps" type="textarea" :rows="2" placeholder="每行一条" /></n-form-item>
            <n-form-item label="验证点"><n-input v-model:value="form.verification_points" type="textarea" :rows="3" placeholder="每行一条预期" /></n-form-item>
          </n-form>
        </template>
        <n-input v-else v-model:value="yamlText" type="textarea" :rows="18" class="mono" />
      </n-tab-pane>
      <n-tab-pane name="gates" :tab="`门禁 (${draft.gate_result.items?.length || 0})`">
        <n-alert v-if="draft.gate_result.passed && !draft.gate_result.warnings?.length"
                 type="success" title="G1-G11 全部通过" />
        <p v-for="(i, idx) in draft.gate_result.items" :key="idx">
          <n-tag size="small" :bordered="false" :type="i.level === 'error' ? 'error' : 'warning'">{{ i.gate }}</n-tag>
          {{ i.message }}
        </p>
        <template v-if="draft.gate_result.heal_history?.length">
          <p><b>自动自愈记录</b></p>
          <p v-for="h in draft.gate_result.heal_history" :key="h.attempt">
            第 {{ h.attempt }} 次：{{ h.errors_before.join('；') }} → {{ h.errors_after.length ? h.errors_after.join('；') : '已修复' }}
          </p>
        </template>
      </n-tab-pane>
      <n-tab-pane name="review" :tab="`审稿意见 (${draft.findings.length})`">
        <n-alert v-if="draft.review_status === 'failed'" type="error"
                 title="审稿失败（重试1次仍失败），不阻塞采纳" />
        <p v-else-if="!draft.findings.length">reviewer 无意见。</p>
        <p v-for="f in draft.findings" :key="f.id">
          <n-tag size="small" :bordered="false">{{ f.category }}</n-tag>
          <b>{{ f.target }}</b>：{{ f.action }}（{{ f.reason }}）
        </p>
      </n-tab-pane>
      <n-tab-pane v-if="draft.diff" name="diff" tab="与上一版 diff">
        <p v-for="(d, idx) in draft.diff.items" :key="idx">
          <n-tag size="small" :bordered="false"
                 :type="{ added: 'success', removed: 'error', changed: 'warning' }[d.type]">{{ d.type }}</n-tag>
          {{ d.path }}：{{ JSON.stringify(d.before) }} → {{ JSON.stringify(d.after) }}
        </p>
        <pre class="mono">{{ draft.diff.text_diff }}</pre>
      </n-tab-pane>
    </n-tabs>

    <div v-if="draft.status === 'pending'" style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;align-items:center">
      <template v-if="!editing">
        <n-button type="primary" :disabled="!draft.gate_result.passed" @click="adopt">采纳落盘</n-button>
        <n-button @click="startEdit">手动编辑</n-button>
        <n-button type="error" secondary @click="discard">弃用</n-button>
        <span v-if="!draft.gate_result.passed" class="err-text">门禁 Error 未修复，不可采纳</span>
      </template>
      <template v-else>
        <n-button type="primary" @click="saveEdit">保存为新版（过门禁+审稿）</n-button>
        <n-button @click="editing = false">取消</n-button>
      </template>
    </div>
    <p v-if="draft.adopted_commit_hash" class="ok-text">commit {{ draft.adopted_commit_hash.slice(0, 8) }}</p>
  </n-card>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { NCard, NTag, NSelect, NTabs, NTabPane, NAlert, NForm, NFormItem, NInput, NButton } from 'naive-ui'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
const props = defineProps({ draftId: Number, refreshKey: Number })
const emit = defineEmits(['changed'])
const draft = ref(null), selectedId = ref(null), editing = ref(false)
const form = ref({}), yamlText = ref('')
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
}
async function adopt() {
  try {
    if (draft.value.gate_result.warnings?.length) {
      await confirm('草案有 Warning（' +
        draft.value.gate_result.warnings.map(w => w.message).join('；') + '），确认采纳？', 'Warning 确认')
    }
    const r = await api.adoptDraft(draft.value.id, true)
    message.success(`已采纳 ${r.file_path}，commit ${r.commit_hash.slice(0, 8)}`)
    emit('changed')
  } catch (e) {
    if (e !== 'cancel') message.error(errText(e))
  }
}
async function discard() {
  await api.discardDraft(draft.value.id)
  message.success('已弃用')
  emit('changed')
}
</script>

<style scoped>
.draft-card { margin: 10px 0; border: 1px solid #bcd8cf; border-left: 4px solid #0e6b5c;
  border-radius: 14px; text-align: left; }
</style>
