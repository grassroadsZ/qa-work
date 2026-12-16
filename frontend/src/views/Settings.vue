<template>
  <div class="flex flex-col gap-6">
    <!-- 状态卡 -->
    <div class="page-card flex flex-wrap items-center gap-x-6 gap-y-2 p-6">
      <span class="flex items-center gap-2 text-sm">
        <UIcon name="i-lucide-bot" class="size-4.5 text-[#0e6b5c]" />
        AI 模式
        <UBadge :color="cfg.ai_mode === 'real' ? 'success' : 'warning'" variant="subtle">
          {{ cfg.ai_mode === 'real' ? '真实模型' : 'mock 替身' }}
        </UBadge>
      </span>
      <span class="text-sm text-[#515156]">配置来源：<strong>{{ sourceLabel }}</strong></span>
      <span v-if="cfg.model" class="text-sm text-[#515156]">默认模型：<strong>{{ cfg.model }}</strong></span>
      <span v-if="cfg.api_key_set" class="text-sm text-[#515156]">API Key：{{ cfg.api_key_masked }}</span>
      <span class="flex-1" />
      <UButton v-if="cfg.ui_configured" color="error" variant="soft" icon="i-lucide-trash-2"
               :loading="busy" @click="clearAll">删除界面配置（恢复 mock）</UButton>
    </div>
    <p v-if="cfg.warning" class="text-[13px] text-[#515156]">{{ cfg.warning }}</p>
    <p v-if="cfg.secret_key_note" class="text-[13px] text-[#515156]">{{ cfg.secret_key_note }}</p>

    <!-- 全局默认配置 -->
    <div class="page-card p-6">
      <h3 class="mb-1 flex items-center gap-2 text-[15px] font-semibold">
        <UIcon name="i-lucide-plug-zap" class="size-4.5 text-[#0e6b5c]" /> Magpie 网关（全局默认）
      </h3>
      <p class="mb-4 text-xs leading-relaxed text-[#515156]">
        保存后热生效不重启。优先级：界面配置 &gt; 环境变量 MAGPIE_* &gt; config.yaml。
        网关地址写到 /v1，如 http://127.0.0.1:8080/v1。
      </p>
      <div class="grid gap-4 md:grid-cols-2">
        <UFormField label="网关地址 base_url">
          <UInput v-model="form.base_url" class="w-full" placeholder="http://127.0.0.1:8080/v1" />
        </UFormField>
        <UFormField label="API Key" :hint="cfg.api_key_set ? `已配置 ${cfg.api_key_masked}，留空不改` : '未配置'">
          <UInput v-model="form.api_key" type="password" class="w-full" placeholder="留空 = 不改原值" />
        </UFormField>
        <UFormField label="默认模型 model" hint="测试连接后可下拉选择，也可手填">
          <UInputMenu v-model="form.model" :items="modelOptions" create-item class="w-full"
                      placeholder="如 gpt-5 / claude-sonnet-4-5" @create="addModel" />
        </UFormField>
        <UFormField label="审稿模型 reviewer_model（可选）" hint="reviewer 类 Agent 默认用它，留空同默认模型">
          <UInputMenu v-model="form.reviewer_model" :items="modelOptions" create-item class="w-full"
                      placeholder="留空 = 同默认模型" @create="addModel" />
        </UFormField>
        <UFormField label="模型调用超时 timeout_seconds（秒）"
                    hint="单次模型调用最长等待，长需求评审/生成慢时调大；默认 600，范围 10-3600">
          <UInput v-model.number="form.timeout_seconds" type="number" :min="10" :max="3600"
                  class="w-full" placeholder="600" />
        </UFormField>
      </div>
      <div class="mt-4 flex flex-wrap items-center gap-2">
        <UButton color="primary" icon="i-lucide-save" :loading="busy" @click="save">保存并生效</UButton>
        <UButton color="neutral" variant="outline" icon="i-lucide-activity" :loading="testing" @click="test">
          测试连接
        </UButton>
        <span v-if="testResult" class="text-sm" :class="testResult.ok ? 'text-[#0e6b5c]' : 'text-red-600'">
          {{ testResult.ok
            ? `连接成功 · ${testResult.latency_ms}ms · ${testResult.models.length} 个模型可用`
            : `连接失败 · ${testResult.error}` }}
        </span>
      </div>
      <div v-if="testResult?.ok && testResult.models.length" class="mt-3 flex flex-wrap gap-1.5">
        <UBadge v-for="m in testResult.models" :key="m" color="neutral" variant="subtle"
                class="cursor-pointer" @click="form.model = m">{{ m }}</UBadge>
      </div>
    </div>

    <!-- 每 Agent 模型 -->
    <div class="page-card p-6">
      <h3 class="mb-1 flex items-center gap-2 text-[15px] font-semibold">
        <UIcon name="i-lucide-users" class="size-4.5 text-[#0e6b5c]" /> 各 Agent 模型
      </h3>
      <p class="mb-4 text-xs leading-relaxed text-[#515156]">
        每个 Agent 可单独覆盖模型（也可覆盖网关地址/Key 走不同网关），留空继承全局；
        reviewer 类默认继承审稿模型。改完点上方「保存并生效」。
        意图分流是后端状态机规则，不是 Agent，无需配置。
      </p>
      <div class="overflow-x-auto">
        <table class="w-full min-w-[860px] text-sm">
          <thead>
            <tr class="border-b border-[#e3e3e8] text-left text-xs text-[#515156]">
              <th class="py-2 pr-3 font-normal">Agent</th>
              <th class="py-2 pr-3 font-normal">当前生效模型</th>
              <th class="py-2 pr-3 font-normal">覆盖模型</th>
              <th class="py-2 pr-3 font-normal">覆盖网关（可选）</th>
              <th class="py-2 pr-3 font-normal">覆盖 Key（可选）</th>
              <th class="py-2 font-normal">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in agents" :key="a.key" class="border-b border-[#f5f5f7] align-top">
              <td class="py-3 pr-3">
                <div class="flex items-center gap-1.5 font-normal whitespace-nowrap">
                  {{ a.name }}
                  <UBadge v-if="a.overridden" color="primary" variant="subtle" size="sm">已覆盖</UBadge>
                </div>
                <div class="mt-0.5 max-w-[260px] text-xs leading-relaxed text-[#515156]">{{ a.duty }}</div>
              </td>
              <td class="py-3 pr-3 whitespace-nowrap">
                {{ a.effective_model || '—' }}
                <div class="text-xs text-[#515156]">{{ a.overridden ? '覆盖值' : `继承${a.inherits}` }}</div>
              </td>
              <td class="py-3 pr-3">
                <UInputMenu v-model="a.override_model" :items="modelOptions" create-item class="w-44"
                            :placeholder="`继承${a.inherits}`" @create="addModel" />
              </td>
              <td class="py-3 pr-3">
                <UInput v-model="a.override_base_url" class="w-48" placeholder="继承全局网关" />
              </td>
              <td class="py-3 pr-3">
                <UInput v-model="a.override_api_key" type="password" class="w-40"
                        :placeholder="a.override_api_key_set ? '已配置，留空不改' : '继承全局 Key'" />
              </td>
              <td class="py-3 whitespace-nowrap">
                <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-rotate-ccw"
                         :disabled="!a.overridden && !a.override_model && !a.override_base_url"
                         @click="resetAgent(a)">恢复默认</UButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 数据库备份与恢复 -->
    <div class="page-card p-6">
      <h3 class="mb-1 flex items-center gap-2 text-[15px] font-semibold">
        <UIcon name="i-lucide-database-backup" class="size-4.5 text-[#0e6b5c]" /> 数据库备份
      </h3>
      <p class="mb-4 text-xs leading-relaxed text-[#515156]">
        每日自动备份运行时数据库（对话/草案/执行记录），用例资产靠 Git。恢复前会自动快照当前库，可回滚。
      </p>
      <div class="mb-3">
        <UButton color="neutral" variant="outline" size="sm" :loading="backupBusy" @click="makeBackup">
          立即备份</UButton>
      </div>
      <p v-if="!backupList.length" class="text-sm text-[#515156]">暂无备份</p>
      <div v-for="b in backupList" :key="b.file"
           class="flex flex-wrap items-center gap-3 border-t border-[#f0f0f3] py-2 text-sm">
        <span class="font-mono text-[13px]">{{ b.file }}</span>
        <span class="text-[#515156]">{{ Math.round(b.size / 1024) }} KB</span>
        <span class="flex-1" />
        <UButton color="neutral" variant="ghost" size="sm" :loading="backupBusy"
                 @click="restore(b)">恢复到此备份</UButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { message, confirm, errText } from '../ui'

const cfg = ref({})
const form = ref({ base_url: '', api_key: '', model: '', reviewer_model: '', timeout_seconds: 600 })
const agents = ref([])
const busy = ref(false), testing = ref(false), testResult = ref(null)
const testedModels = ref([])
const modelOptions = computed(() =>
  [...new Set([...testedModels.value, form.value.model, form.value.reviewer_model].filter(Boolean))])
const sourceLabel = computed(() => ({
  ui: '界面配置', env: '环境变量 MAGPIE_*', config_yaml: 'config.yaml', mock: '未配置（mock）',
}[cfg.value.source] || cfg.value.source || '—'))

function apply(data) {
  cfg.value = data
  form.value = { base_url: data.base_url || '', api_key: '', model: data.model || '',
                 reviewer_model: data.reviewer_model || '',
                 timeout_seconds: data.timeout_seconds ?? 600 }
  agents.value = (data.agents || []).map(a => ({ ...a, override_api_key: '' }))
}
async function load() {
  try { apply(await api.aiSettings()) } catch (e) { message.error(errText(e)) }
}
function addModel(m) { if (m && !testedModels.value.includes(m)) testedModels.value.push(m) }
function resetAgent(a) {
  a.override_model = ''; a.override_base_url = ''; a.override_api_key = ''
  a.override_api_key_set = false; a.overridden = false
}
async function save() {
  busy.value = true
  try {
    const payload = { ...form.value, agents: {} }
    for (const a of agents.value) {
      payload.agents[a.key] = { model: a.override_model || '', base_url: a.override_base_url || '',
                                api_key: a.override_api_key || '',
                                keep_api_key: a.override_api_key_set }
    }
    apply(await api.saveAiSettings(payload))
    message.success(cfg.value.ai_mode === 'real' ? '已保存，真实模型生效' : '已保存（配置不全，仍为 mock）')
  } catch (e) { message.error(errText(e)) } finally { busy.value = false }
}
async function test() {
  testing.value = true; testResult.value = null
  try {
    testResult.value = await api.testAiSettings({ ...form.value })
    if (testResult.value.ok) testedModels.value = testResult.value.models
  } catch (e) { testResult.value = { ok: false, error: errText(e), models: [] } }
  finally { testing.value = false }
}
async function clearAll() {
  try {
    await confirm('删除界面保存的 Magpie 配置（含各 Agent 覆盖）？将恢复到环境变量/config.yaml，都没有则回到 mock 模式。', '删除界面配置')
  } catch { return }
  busy.value = true
  try {
    apply(await api.deleteAiSettings())
    message.success('界面配置已删除')
  } catch (e) { message.error(errText(e)) } finally { busy.value = false }
}
const backupList = ref([]), backupBusy = ref(false)
async function loadBackups() { backupList.value = await api.backups().catch(() => []) }
async function makeBackup() {
  backupBusy.value = true
  try { await api.createBackup(); message.success('备份已生成'); await loadBackups() }
  catch (e) { message.error(errText(e)) } finally { backupBusy.value = false }
}
async function restore(b) {
  try {
    await confirm(`恢复到备份 ${b.file}？当前运行时数据将被覆盖（恢复前自动快照，可回滚）。`, '恢复备份')
  } catch { return }
  backupBusy.value = true
  try {
    await api.restoreBackup(b.file)
    message.success('已恢复，刷新页面查看')
    await loadBackups()
  } catch (e) { message.error(errText(e)) } finally { backupBusy.value = false }
}
onMounted(() => { load(); loadBackups() })
</script>
