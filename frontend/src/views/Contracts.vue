<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <UButton color="primary" variant="solid" :loading="syncing" @click="openSyncSelect">去同步 Apifox</UButton>
      <UButton color="neutral" variant="outline" :loading="detecting" @click="detect">本地变更检测</UButton>
      <UButton color="neutral" variant="outline" @click="openConfig">Apifox 服务配置</UButton>
      <UButton color="neutral" variant="outline" icon="i-lucide-plus" @click="openManual()">手动添加接口</UButton>
      <span v-if="!serviceNames.length" class="muted">未配置 Apifox 服务</span>
      <span v-for="name in serviceNames" :key="name"
            class="inline-flex items-center gap-1 rounded-full bg-[#f5f5f7] py-1 pr-1 pl-3 text-[13px]">
        {{ name }}
        <UButton color="neutral" variant="ghost" size="xs" icon="i-lucide-refresh-cw"
                 :loading="syncingOne === name" :disabled="syncing"
                 :aria-label="`只同步 ${name}`" :title="`只同步 ${name}`"
                 @click="syncServices([name])" />
      </span>
      <UBadge color="warning" v-if="pendingTotal">
        待处理影响 {{ pendingTotal }}</UBadge>
      <UButton v-if="allTotalImpacts" color="neutral" variant="link" size="sm"
               @click="toggleHistory">{{ showHistory ? '收起影响历史' : `影响历史（${allTotalImpacts}）` }}</UButton>
    </div>
    <UAlert v-if="warning && !warningDismissed" color="warning" :title="warning"
            style="margin-bottom:24px" variant="subtle" close @update:open="dismissWarning" />

    <UCard v-if="lastChanges.length" class="mb-4">
      <template #header>
        <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
          <strong>最近同步变更清单</strong>
          <span class="text-[13px] text-[#515156]">变更后系统自动生成，无需填写 · 共 {{ lastChanges.length }} 项，按模块分组</span>
          <span class="flex-1" />
          <UButton color="neutral" variant="link" size="sm" @click="showChanges = !showChanges">
            {{ showChanges ? '收起' : '展开' }}</UButton>
        </div>
      </template>
      <template v-if="showChanges">
        <template v-for="(row, i) in changePageRows" :key="i">
          <p v-if="row.group" class="mt-3 mb-1 text-[13px] font-semibold first:mt-0">
            {{ row.group }} <span class="font-normal text-[#515156]">（{{ row.count }} 项）</span></p>
          <p v-else style="margin:4px 0">
            <UBadge size="sm" :color="row.breaking ? 'error' : 'neutral'">{{ row.text }}</UBadge>
          </p>
        </template>
        <div v-if="lastChanges.length > changePageSize" class="mt-4 flex items-center gap-3">
          <UPagination v-model:page="changePage" :total="lastChanges.length"
                       :items-per-page="changePageSize" :sibling-count="1" />
          <span class="text-[13px] text-[#515156]">第 {{ changePage }} / {{ Math.ceil(lastChanges.length / changePageSize) }} 页</span>
        </div>
      </template>
    </UCard>

    <UCard v-if="pendingTotal || showHistory" style="margin-bottom:24px;border-radius:16px">
      <template #header>
        <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
          <strong>变更影响清单</strong>
          <span class="text-[13px] text-[#515156]">变更后系统自动生成，无需填写；逐条选 AI 同步、确认无需修改或忽略</span>
          <span class="flex-1" />
          <span class="text-[13px] text-[#515156]">筛选</span>
          <div class="inline-flex rounded-[10px] bg-[#f5f5f7] p-1" role="tablist" aria-label="影响清单筛选">
            <button type="button" role="tab" :aria-selected="impactFilter === 'pending'"
                    class="rounded-[8px] px-3 py-1.5 text-[13px]"
                    :class="impactFilter === 'pending' ? 'bg-white font-semibold shadow-sm' : 'text-[#515156]'"
                    @click="setImpactFilter('pending')">待处理 {{ pendingTotal }}</button>
            <button type="button" role="tab" :aria-selected="impactFilter === ''"
                    class="rounded-[8px] px-3 py-1.5 text-[13px]"
                    :class="impactFilter === '' ? 'bg-white font-semibold shadow-sm' : 'text-[#515156]'"
                    @click="setImpactFilter('')">全部 {{ allTotalImpacts }}</button>
          </div>
        </div>
      </template>
      <UEmpty v-if="!impactItems.length"
              :title="impactFilter === 'pending' && allTotalImpacts ? '没有待处理的影响项' : '暂无影响项'"
              description="同步 Apifox 后，接口变更影响到的用例会自动出现在这里。" />
      <template v-else>
        <div class="overflow-x-auto"><UTable empty="暂无数据" :columns="impactColumns" :data="impactItems" /></div>
        <div v-if="impactTotal > impactPageSize" class="mt-4 flex items-center gap-3">
          <UPagination v-model:page="impactPage" :total="impactTotal"
                       :items-per-page="impactPageSize" :sibling-count="1"
                       @update:page="loadImpacts" />
          <span class="text-[13px] text-[#515156]">共 {{ impactTotal }} 条 · 第 {{ impactPage }} / {{ Math.ceil(impactTotal / impactPageSize) }} 页</span>
        </div>
      </template>
      <DraftCard v-if="syncDraftId" :draft-id="syncDraftId" :refresh-key="draftKey" @changed="onDraftChanged" />
    </UCard>

    <div v-if="allTotal" class="toolbar">
      <UInput v-model="keyword" placeholder="搜索接口：路径 / 说明 / 模块" class="w-72 max-w-[80vw]" icon="i-lucide-search"
              @update:model-value="onKeyword" />
      <USelect v-model="method" :items="methodOptions" style="width:130px" aria-label="方法筛选"
               @update:model-value="reloadContracts" />
      <span class="muted">{{ total }} / {{ allTotal }} 个接口{{ selectedLabel ? ` · ${selectedLabel}` : '' }}</span>
      <UButton color="primary" variant="outline" icon="i-lucide-radar" :disabled="!total"
               @click="inspectFiltered">巡检当前筛选</UButton>
    </div>
    <UEmpty v-if="!allTotal" title="接口库还是空的"
            description="配置 Apifox 分享链接后同步拉取；不在 Apifox 里的自定义接口，手动添加。">
      <template #actions>
        <UButton color="primary" @click="openSyncSelect">同步 Apifox</UButton>
        <UButton color="neutral" variant="outline" icon="i-lucide-plus" @click="openManual()">手动添加第一个接口</UButton>
      </template>
    </UEmpty>
    <div v-else class="flex flex-col gap-6 lg:flex-row lg:items-start">
      <aside class="page-card max-h-56 w-full shrink-0 overflow-y-auto p-3 lg:sticky lg:top-6 lg:max-h-[calc(100vh-48px)] lg:w-64" aria-label="模块树">
        <button type="button" class="flex w-full items-center gap-2 rounded-[10px] px-3 py-2 text-left text-sm"
                :class="!selectedService ? 'bg-[#f5f5f7] font-semibold text-[#0e6b5c]' : 'hover:bg-[#f5f5f7]'"
                @click="selectModule('', '')">
          <span class="flex-1 truncate">全部接口</span>
          <span class="text-xs text-[#515156]">{{ allTotal }}</span>
        </button>
        <div v-for="node in treeRows" :key="node.key" class="flex items-center"
             :style="{ paddingLeft: `${node.depth * 16}px` }">
          <button v-if="node.hasChildren" type="button" class="grid size-6 shrink-0 place-items-center text-[#515156]"
                  :aria-label="collapsed.has(node.key) ? '展开' : '折叠'" @click="toggleNode(node.key)">
            <UIcon :name="collapsed.has(node.key) ? 'i-lucide-chevron-right' : 'i-lucide-chevron-down'" class="size-4" />
          </button>
          <span v-else class="size-6 shrink-0" />
          <button type="button" class="flex min-w-0 flex-1 items-center gap-2 rounded-[10px] px-2 py-1.5 text-left text-sm"
                  :class="isSelected(node) ? 'bg-[#f5f5f7] font-semibold text-[#0e6b5c]' : 'hover:bg-[#f5f5f7]'"
                  :title="node.path || node.name" @click="selectModule(node.service, node.path)">
            <span class="flex-1 truncate">{{ node.name }}</span>
            <span class="text-xs text-[#515156]">{{ node.count }}</span>
          </button>
        </div>
      </aside>
      <div class="min-w-0 flex-1">
        <div class="page-card overflow-x-auto">
          <UTable :columns="columns" :data="rows" empty="没有匹配的接口，换个关键词或模块试试" :ui="{ tr: 'cursor-pointer' }"
                  @select="(e, row) => open(row.original)" />
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <UPagination v-model:page="page" :total="total" :items-per-page="pageSize"
                       :sibling-count="1" @update:page="loadContracts" />
          <USelect v-model="pageSize" :items="pageSizeOptions" style="width:110px" aria-label="每页条数"
                   @update:model-value="reloadContracts" />
          <span class="text-[13px] text-[#515156]">共 {{ total }} 条 · 第 {{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} 页</span>
        </div>
      </div>
    </div>
    <USlideover v-model:open="show" :title="detail?.api_key || ''" :ui="{ content: 'max-w-2xl' }">
      <template #body>
        <template v-if="detail">
          <div class="mb-4 flex flex-wrap items-center gap-2">
            <UBadge v-if="detail.manual" color="neutral">手动</UBadge>
            <UBadge v-if="detail.source_conflict" color="warning">与 Apifox 同名冲突</UBadge>
            <span v-if="detail.module" class="text-[13px] text-[#515156]">模块：{{ detail.service }} / {{ detail.module }}</span>
            <span class="flex-1" />
            <template v-if="detail.manual">
              <UButton color="neutral" variant="outline" size="sm" @click="openManual(detail)">编辑</UButton>
              <UButton color="error" variant="outline" size="sm" @click="askDeleteManual">删除</UButton>
            </template>
          </div>
          <UAlert v-if="detail.source_conflict" color="warning" variant="subtle" class="mb-4"
                  title="这个接口手动版与 Apifox 版同名，当前保留手动版"
                  description="改用 Apifox 版会删除手动文件，并把字段变更传导到受影响用例。">
            <template #actions>
              <UButton color="neutral" variant="outline" size="sm"
                       @click="resolveConflict(detail.api_key, 'keep_manual')">保留手动</UButton>
              <UButton color="warning" variant="solid" size="sm"
                       @click="resolveConflict(detail.api_key, 'use_apifox')">用 Apifox 覆盖</UButton>
            </template>
          </UAlert>
          <template v-for="sec in sections" :key="sec.key">
            <template v-if="detail[sec.key]?.length">
              <h4>{{ sec.label }}</h4>
              <UTable empty="暂无数据" :columns="fieldColumns" :data="detail[sec.key]" />
            </template>
          </template>
        </template>
      </template>
    </USlideover>


    <UModal v-model:open="showManual" :title="manualForm.original_api_key ? '编辑手动接口' : '手动添加接口'"
            description="不在 Apifox 里的自定义接口，保存到资产仓库 contracts/<服务>/manual/，同步不会覆盖。"
            :ui="{ content: 'w-[min(860px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="mb-5 inline-flex rounded-[10px] bg-[#f5f5f7] p-1" role="tablist" aria-label="添加方式">
          <button type="button" role="tab" :aria-selected="manualMode === 'form'"
                  class="rounded-[8px] px-3 py-1.5 text-[13px]"
                  :class="manualMode === 'form' ? 'bg-white font-semibold shadow-sm' : 'text-[#515156]'"
                  @click="manualMode = 'form'">表单填写</button>
          <button type="button" role="tab" :aria-selected="manualMode === 'paste'"
                  class="rounded-[8px] px-3 py-1.5 text-[13px]"
                  :class="manualMode === 'paste' ? 'bg-white font-semibold shadow-sm' : 'text-[#515156]'"
                  @click="manualMode = 'paste'">粘贴 OpenAPI</button>
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <UFormField label="服务" required hint="可选已有服务，也可新建">
            <UInput v-model="manualForm.service" list="manual-services" placeholder="如 vonci" class="w-full" />
            <datalist id="manual-services"><option v-for="n in manualServiceOptions" :key="n" :value="n" /></datalist>
          </UFormField>
          <UFormField label="模块路径" hint="如 交易/委托下单">
            <UInput v-model="manualForm.module" placeholder="交易/委托下单" class="w-full" />
          </UFormField>
        </div>
        <template v-if="manualMode === 'form'">
          <div class="mt-4 grid gap-4 sm:grid-cols-[140px_1fr]">
            <UFormField label="方法" required>
              <USelect v-model="manualForm.method" :items="['GET','POST','PUT','PATCH','DELETE']" class="w-full" />
            </UFormField>
            <UFormField label="路径" required>
              <UInput v-model="manualForm.path" placeholder="/api/v1/app/custom-orders" class="w-full font-mono" />
            </UFormField>
          </div>
          <UFormField label="说明" class="mt-4">
            <UInput v-model="manualForm.summary" placeholder="如 自定义委托下单" class="w-full" />
          </UFormField>
          <div class="mt-6">
            <div class="mb-2 flex items-center gap-2"><strong class="text-sm">请求参数</strong>
              <span class="flex-1" />
              <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                       @click="manualForm.params.push(emptyParam())">加参数</UButton></div>
            <div v-for="(row, i) in manualForm.params" :key="i"
                 class="mb-2 grid items-end gap-2 sm:grid-cols-[1fr_110px_110px_64px_1fr_36px]">
              <UFormField :label="i === 0 ? '参数名' : undefined">
                <UInput v-model="row.name" placeholder="symbol" class="w-full font-mono" /></UFormField>
              <UFormField :label="i === 0 ? '位置' : undefined">
                <USelect v-model="row.location" :items="locationOptions" class="w-full" /></UFormField>
              <UFormField :label="i === 0 ? '类型' : undefined">
                <USelect v-model="row.type" :items="typeOptions" class="w-full" /></UFormField>
              <UCheckbox v-model="row.required" label="必填" class="pb-2" />
              <UFormField :label="i === 0 ? '说明' : undefined">
                <UInput v-model="row.description" placeholder="证券代码" class="w-full" /></UFormField>
              <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                       :aria-label="`删除参数 ${i + 1}`" @click="manualForm.params.splice(i, 1)" />
            </div>
          </div>
          <div class="mt-6">
            <div class="mb-2 flex items-center gap-2"><strong class="text-sm">响应字段</strong>
              <span class="flex-1" />
              <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                       @click="manualForm.response_fields.push(emptyField())">加字段</UButton></div>
            <div v-for="(row, i) in manualForm.response_fields" :key="i"
                 class="mb-2 grid items-end gap-2 sm:grid-cols-[1fr_110px_1fr_36px]">
              <UFormField :label="i === 0 ? '字段名' : undefined">
                <UInput v-model="row.name" placeholder="data.order_id" class="w-full font-mono" /></UFormField>
              <UFormField :label="i === 0 ? '类型' : undefined">
                <USelect v-model="row.type" :items="typeOptions" class="w-full" /></UFormField>
              <UFormField :label="i === 0 ? '说明' : undefined">
                <UInput v-model="row.description" placeholder="委托编号" class="w-full" /></UFormField>
              <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                       :aria-label="`删除响应字段 ${i + 1}`" @click="manualForm.response_fields.splice(i, 1)" />
            </div>
          </div>
        </template>
        <UFormField v-else label="OpenAPI YAML / JSON 片段" class="mt-4"
                    hint="粘贴单个接口的 OpenAPI 定义，服务与模块用上方填写">
          <UTextarea v-model="manualForm.openapi_text" :rows="14" class="w-full font-mono text-[13px]"
                     placeholder="openapi: 3.0.3&#10;paths:&#10;  /api/v1/app/custom-orders:&#10;    post: ..." />
        </UFormField>
      </template>
      <template #footer>
        <div class="flex w-full items-center gap-2">
          <span class="hidden text-xs text-[#515156] sm:inline">保存后提交到资产仓库 Git，AI 选接口与门禁都会包含它</span>
          <span class="flex-1" />
          <UButton color="neutral" variant="outline" @click="showManual = false">取消</UButton>
          <UButton color="primary" variant="solid" class="whitespace-nowrap" :loading="savingManual" @click="saveManual">保存接口</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showDeleteManual" title="删除手动接口"
            :description="`删除 ${detail?.api_key || ''}？删除会提交到资产仓库 Git。`"
            :ui="{ content: 'w-[min(480px,calc(100vw-32px))] max-w-none' }">
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showDeleteManual = false">取消</UButton>
          <UButton color="error" variant="solid" :loading="deletingManual" @click="deleteManual">确认删除</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showConflicts" title="手动接口与 Apifox 同名冲突"
            description="默认保留手动接口，Apifox 同名接口不生效。需要改用 Apifox 版的逐条点覆盖。"
            :ui="{ content: 'w-[min(640px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-2">
          <div v-for="c in syncConflicts" :key="c.api_key"
               class="flex flex-wrap items-center gap-3 rounded-2xl border border-[#d9d9df] px-4 py-3">
            <div class="min-w-0 flex-1">
              <div class="truncate font-mono text-[13px]" :title="c.api_key">{{ c.api_key }}</div>
              <div class="text-[13px] text-[#515156]">{{ c.summary || '手动版当前生效' }}</div>
            </div>
            <UButton color="neutral" variant="outline" size="sm"
                     @click="resolveConflict(c.api_key, 'keep_manual')">保留手动</UButton>
            <UButton color="warning" variant="solid" size="sm"
                     @click="resolveConflict(c.api_key, 'use_apifox')">用 Apifox 覆盖</UButton>
          </div>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showConflicts = false">取消</UButton>
          <UButton color="primary" variant="solid" @click="showConflicts = false">全部保留手动</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showSyncSelect" title="选择要同步的服务"
            description="只同步勾选的服务，没勾的保持不变。"
            :ui="{ content: 'w-[min(560px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-2">
          <div v-for="name in serviceNames" :key="name" data-testid="sync-service-row"
               class="flex items-center gap-3 rounded-2xl border border-[#d9d9df] bg-white px-4 py-3">
            <UCheckbox :model-value="syncChecked.includes(name)"
                       :aria-label="`同步 ${name}`"
                       @update:model-value="toggleSyncChecked(name, $event)" />
            <div class="min-w-0 flex-1">
              <div class="truncate text-sm font-semibold">{{ name }}</div>
              <div class="text-[13px] text-[#515156]">
                {{ serviceMeta[name]?.api_count ?? 0 }} 个接口 ·
                {{ serviceMeta[name]?.last_synced_at
                   ? `上次同步 ${formatTime(serviceMeta[name].last_synced_at)}` : '从未同步' }}
              </div>
            </div>
            <UButton color="neutral" variant="outline" size="sm"
                     :loading="syncingOne === name" :disabled="syncing"
                     @click="syncServices([name])">只同步这个</UButton>
          </div>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full items-center gap-2">
          <span class="text-xs text-[#515156]">将同步 {{ syncChecked.length }} 个服务</span>
          <span class="flex-1" />
          <UButton color="neutral" variant="outline" @click="showSyncSelect = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="syncing"
                   :disabled="!syncChecked.length" @click="confirmSync">
            同步选中的 {{ syncChecked.length }} 个服务</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showConfig" title="Apifox 服务配置"
            description="每个服务填分享链接与分享密码，同步时拉取接口定义到接口库。空行保存时自动忽略。"
            :ui="{ content: 'w-[min(720px,calc(100vw-32px))] max-w-none' }">
      <template #body>
      <p v-if="warning" class="mb-4 text-[13px] text-[#515156]">{{ warning }}</p>
      <div class="flex flex-col gap-4">
        <section v-for="(row, i) in configRows" :key="i" data-testid="apifox-service-card"
                 class="rounded-2xl border border-[#d9d9df] bg-white p-4">
          <div class="mb-3 flex items-center gap-2">
            <strong class="text-sm">服务 {{ i + 1 }}{{ row.name.trim() ? ` · ${row.name.trim()}` : '' }}</strong>
            <UBadge v-if="row.password_set" size="sm" :color="row.encrypted ? 'success' : 'warning'">
              {{ row.encrypted ? '密码已加密' : '密码明文' }}</UBadge>
            <span class="flex-1" />
            <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                     :aria-label="`删除服务 ${i + 1}`" @click="configRows.splice(i, 1)">删除</UButton>
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <UFormField label="服务名">
              <UInput v-model="row.name" placeholder="如 vonci" class="w-full" />
            </UFormField>
            <UFormField label="分享链接" class="sm:col-span-2">
              <UInput v-model="row.share_url" placeholder="https://s.apifox.cn/…" class="w-full" />
            </UFormField>
            <UFormField label="分享密码">
              <UInput v-model="row.password" type="password" class="w-full"
                      :placeholder="row.password_set ? '已设置，留空或 *** 保留原密码' : 'Apifox 分享密码'" />
            </UFormField>
          </div>
        </section>
        <UButton color="neutral" variant="outline" icon="i-lucide-plus" class="self-start"
                 @click="configRows.push({ name: '', share_url: '', password: '' })">加一个服务</UButton>
      </div>
      </template>
      <template #footer>
        <div class="flex w-full items-center gap-2">
          <span class="text-xs text-[#515156]">{{ filledCount }} 个服务将保存{{ emptyCount ? `，${emptyCount} 个空行忽略` : '' }}</span>
          <span class="flex-1" />
          <UButton color="neutral" variant="outline" @click="showConfig = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="savingConfig" @click="saveConfig">保存</UButton>
        </div>
      </template>
    </UModal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { badge, btn, space } from '../render'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const router = useRouter()
const rows = ref([]), detail = ref(null), show = ref(false)
const keyword = ref(''), method = ref('ALL'), page = ref(1), pageSize = ref(50)
const total = ref(0), allTotal = ref(0), modules = ref([])
const selectedService = ref(''), selectedModule = ref(''), collapsed = ref(new Set())
const methodOptions = [{ label: '全部方法', value: 'ALL' },
  ...['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map(m => ({ label: m, value: m }))]
const pageSizeOptions = [20, 50, 100].map(n => ({ label: `每页 ${n}`, value: n }))
const selectedLabel = computed(() => selectedService.value
  ? selectedService.value + (selectedModule.value ? ` / ${selectedModule.value}` : '') : '')
const treeRows = computed(() => {
  const out = []
  const walk = (node, service, depth) => {
    const key = `${service}|${node.path}`
    out.push({ key, service, name: node.name, path: node.path, count: node.count,
               depth, hasChildren: !!node.children.length })
    if (!collapsed.value.has(key)) node.children.forEach(c => walk(c, service, depth + 1))
  }
  modules.value.forEach(svc => walk(svc, svc.name, 0))
  return out
})
function toggleNode(key) {
  const s = new Set(collapsed.value)
  s.has(key) ? s.delete(key) : s.add(key)
  collapsed.value = s
}
const isSelected = (node) => selectedService.value === node.service && selectedModule.value === node.path
function selectModule(service, module) {
  selectedService.value = service; selectedModule.value = module; reloadContracts()
}
// 巡检入口不做专用流程：按当前筛选拼一句话任务，跳对话由通用任务 Agent 出计划
function inspectFiltered() {
  const parts = []
  if (selectedService.value) parts.push(`服务 ${selectedService.value}`)
  if (selectedModule.value) parts.push(`模块 ${selectedModule.value}`)
  if (method.value !== 'ALL') parts.push(`方法 ${method.value}`)
  if (keyword.value.trim()) parts.push(`关键词「${keyword.value.trim()}」`)
  const scope = parts.length ? parts.join('，') : '全部接口'
  router.push({ path: '/chat', query: {
    prefill: `巡检当前筛选的接口（${scope}，共 ${total.value} 个）`, autosend: 1 } })
}
let kwTimer = null
function onKeyword() { clearTimeout(kwTimer); kwTimer = setTimeout(reloadContracts, 300) }
function reloadContracts() { page.value = 1; loadContracts() }
async function loadContracts() {
  const r = await api.contracts(props.pid, {
    service: selectedService.value, module: selectedModule.value,
    method: method.value === 'ALL' ? '' : method.value,
    keyword: keyword.value.trim(), page: page.value, page_size: pageSize.value })
  rows.value = r.items; total.value = r.total; allTotal.value = r.all_total; modules.value = r.modules
}
const impactItems = ref([]), impactFilter = ref('pending'), showHistory = ref(false)
const impactPage = ref(1), impactPageSize = 20, impactTotal = ref(0)
const pendingTotal = ref(0), allTotalImpacts = ref(0)
function toggleHistory() {
  showHistory.value = !showHistory.value
  if (showHistory.value && !pendingTotal.value) setImpactFilter('')
}
function setImpactFilter(f) { impactFilter.value = f; impactPage.value = 1; loadImpacts() }
const lastChanges = ref([]), showChanges = ref(true), changePage = ref(1)
const changePageSize = 50
const changePageRows = computed(() => {
  const slice = lastChanges.value.slice((changePage.value - 1) * changePageSize,
                                        changePage.value * changePageSize)
  const counts = {}
  lastChanges.value.forEach(c => { counts[c.module] = (counts[c.module] || 0) + 1 })
  const out = []; let lastGroup = null
  for (const c of slice) {
    if (c.module !== lastGroup) { out.push({ group: c.module, count: counts[c.module] }); lastGroup = c.module }
    out.push(c)
  }
  return out
})
function zipChanges(changes, texts) {
  return (texts || []).map((text, i) => ({
    text, module: changes?.[i]?.module || '未分组',
    breaking: !!changes?.[i]?.is_breaking || text.includes('删除接口') }))
    .sort((a, b) => a.module.localeCompare(b.module, 'zh'))
}
const warning = ref(''), serviceNames = ref([]), serviceMeta = ref({})
const showSyncSelect = ref(false), syncChecked = ref([]), syncingOne = ref('')
const warningDismissed = ref(localStorage.getItem('qa-secret-warning-dismissed') === '1')
function dismissWarning() {
  warningDismissed.value = true
  localStorage.setItem('qa-secret-warning-dismissed', '1')
}
const syncing = ref(false), detecting = ref(false), acting = ref(null)
const syncDraftId = ref(null), draftKey = ref(0)
const showConfig = ref(false), configRows = ref([]), savingConfig = ref(false)
const filledCount = computed(() => configRows.value.filter(r => r.name.trim()).length)
const emptyCount = computed(() => configRows.value.length - filledCount.value)
const sections = [
  { key: 'path_params', label: '路径参数' }, { key: 'query', label: 'Query 参数' },
  { key: 'headers', label: '请求头' }, { key: 'body_fields', label: '请求体字段' },
  { key: 'response_fields', label: '响应字段' },
]
const isApiRemoved = (row) => (row.detail?.changes || []).some(c => c.change_type === 'api_removed')
const err = (e) => message.error(errText(e))

const columns = [
  { accessorKey: 'service', header: '服务', size: 120,
    meta: { class: { th: 'w-[120px]', td: 'w-[120px] max-w-[120px] truncate' } },
    cell: ({ row }) => h('span', { title: row.original.service }, row.original.service) },
  { id: 'method', header: '方法', size: 88,
    meta: { class: { th: 'w-[88px]', td: 'w-[88px]' } },
    cell: ({ row }) =>
      badge(row.original.method === 'GET' ? 'info' : 'primary', row.original.method) },
  { accessorKey: 'path', header: '路径', size: 440,
    meta: { class: { th: 'w-[440px]', td: 'w-[440px] max-w-[440px]' } },
    cell: ({ row }) => h('span', { class: 'font-mono text-[13px] break-all', title: row.original.path }, row.original.path) },
  { accessorKey: 'module', header: '模块', size: 160,
    meta: { class: { th: 'w-[160px]', td: 'w-[160px] max-w-[160px]' } },
    cell: ({ row }) => h('span', { class: 'block truncate text-[13px] text-[#515156]', title: row.original.module }, row.original.module) },
  { accessorKey: 'summary', header: '说明',
    cell: ({ row }) => h('span', { class: 'flex items-center gap-2' }, [
      h('span', { class: 'truncate', title: row.original.summary }, row.original.summary),
      row.original.manual ? badge('neutral', '手动') : null,
      row.original.source_conflict ? badge('warning', '冲突') : null,
    ]) },
]
const fieldColumns = [
  { accessorKey: 'path', header: '字段',
    cell: ({ row }) => h('span', { class: 'font-mono text-[13px] break-all', title: row.original.path }, row.original.path) },
  { accessorKey: 'type', header: '类型', size: 120, meta: { class: { th: 'w-28', td: 'w-28' } },
    cell: ({ row }) => row.original.format ? `${row.original.type}/${row.original.format}` : row.original.type },
  { id: 'required', header: '必填', size: 64, meta: { class: { th: 'w-16', td: 'w-16' } },
    cell: ({ row }) => row.original.required ? '是' : '' },
  { accessorKey: 'description', header: '说明',
    cell: ({ row }) => h('span', { class: 'block max-w-[320px] truncate', title: row.original.description }, row.original.description) },
]
const impactColumns = [
  { id: 'source', header: '来源', cell: ({ row }) => h('div', [
      { contract: '接口库变更', functional_case: '功能用例变更', reference: '引用文件变更' }[row.original.source_type] || row.original.source_type,
      h('div', { class: 'muted' }, row.original.source_id) ]) },
  { accessorKey: 'affected_asset_id', header: '受影响' },
  { id: 'summary', header: '变更说明', cell: ({ row }) => h('span', [
      row.original.is_breaking ? badge('error', '破坏性', { class: 'mr-1.5' }) : null,
      row.original.summary ]) },
  { id: 'status', header: '状态', cell: ({ row }) =>
      badge({ pending: 'warning', resolved: 'success', ignored: 'neutral' }[row.original.status],
        { pending: '待处理', resolved: '已同步', ignored: '已忽略' }[row.original.status]) },
  { id: 'ops', header: '操作', cell: ({ row }) => row.original.status !== 'pending' ? null
      : h('div', [
          space([
            btn('AI 同步', { color: 'primary', variant: 'solid', loading: acting.value === row.original.id,
              disabled: isApiRemoved(row.original), onClick: () => aiSync(row.original) }),
            btn('确认无需修改', { loading: acting.value === row.original.id,
              disabled: isApiRemoved(row.original), onClick: () => ack(row.original) }),
            btn('忽略', { loading: acting.value === row.original.id, onClick: () => ignore(row.original) }),
          ]),
          isApiRemoved(row.original) ? h('div', { class: 'err-text' },
            '接口已删除：先改用例不再引用该接口（或标 deprecated），再点忽略') : null,
        ]) },
]
async function load() {
  if (!props.pid) return
  const [, cfg, syncs] = await Promise.all([
    loadContracts(), api.apifoxServices(props.pid), api.contractSyncs(props.pid), loadImpacts()])
  serviceNames.value = Object.keys(cfg.services)
  serviceMeta.value = cfg.services
  warning.value = cfg.warning || ''
  lastChanges.value = zipChanges(syncs[0]?.diff?.changes, syncs[0]?.diff?.change_texts)
  changePage.value = 1
}
async function loadImpacts() {
  const r = await api.impacts(props.pid, {
    status: impactFilter.value, page: impactPage.value, page_size: impactPageSize })
  impactItems.value = r.items; impactTotal.value = r.total
  pendingTotal.value = r.pending_total; allTotalImpacts.value = r.all_total
}
async function open(row) { detail.value = await api.contractDetail(props.pid, row.api_key); show.value = true }

function showResult(r, label) {
  const done = r.results.filter(x => x.ok !== false)
  const failed = r.results.filter(x => x.ok === false)
  const changes = done.flatMap(x => x.change_texts || [])
  const imps = done.flatMap(x => x.impacts || [])
  lastChanges.value = zipChanges(done.flatMap(x => x.changes || []), changes)
  changePage.value = 1; showChanges.value = true
  const auto = r.auto_committed_files?.length
    ? `，已自动提交 ${r.auto_committed_files.length} 个未提交文件` : ''
  if (done.length) {
    const per = done.map(x => x.operation_count != null
      ? `${x.service} ${x.operation_count} 个接口/${(x.changes || []).length} 项变更`
      : x.service).join('，')
    message.success(`${label}完成：${per}，${imps.length} 条受影响用例${auto}`)
  }
  for (const f of failed) message.error(`${f.service} 同步失败：${f.error}`)
  const conflicts = done.flatMap(x => x.manual_conflicts || [])
  if (conflicts.length) {
    syncConflicts.value = conflicts
    showConflicts.value = true
    message.warning(`${conflicts.length} 个手动接口与 Apifox 同名，已默认保留手动版`)
  }
  load()
}
const syncSelectionKey = () => `qa-apifox-sync-selection-${props.pid}`
function openSyncSelect() {
  if (!serviceNames.value.length) {
    message.warning('还没配置 Apifox 服务，先填分享链接')
    openConfig()
    return
  }
  let last = []
  try { last = JSON.parse(localStorage.getItem(syncSelectionKey()) || '[]') } catch { last = [] }
  const kept = last.filter(n => serviceNames.value.includes(n))
  syncChecked.value = kept.length ? kept : [...serviceNames.value]
  showSyncSelect.value = true
}
function toggleSyncChecked(name, on) {
  syncChecked.value = on
    ? [...syncChecked.value, name]
    : syncChecked.value.filter(n => n !== name)
}
function formatTime(iso) {
  const d = new Date(iso)
  return isNaN(d) ? iso : d.toLocaleString('zh-CN', { hour12: false })
}
async function syncServices(names) {
  if (names.length === 1) syncingOne.value = names[0]
  syncing.value = true
  try {
    localStorage.setItem(syncSelectionKey(), JSON.stringify(names))
    showResult(await api.syncContracts(props.pid, names), 'Apifox 同步')
    showSyncSelect.value = false
  } catch (e) { err(e) }
  syncing.value = false; syncingOne.value = ''
}
const confirmSync = () => syncServices([...syncChecked.value])
async function detect() {
  detecting.value = true
  try {
    const r = await api.detectContracts(props.pid)
    if (!r.results.length) message.info((r.message || '无变更') + (r.auto_committed_files?.length ? `，已自动提交 ${r.auto_committed_files.length} 个文件` : ''))
    else showResult(r, '本地变更检测')
  } catch (e) { err(e) }
  detecting.value = false
}
async function aiSync(row) {
  acting.value = row.id
  try {
    const r = await api.impactSyncDraft(props.pid, row.id)
    syncDraftId.value = r.draft.id
    draftKey.value++
    message.success(`已生成 ${row.affected_asset_id} 同步草案，采纳后影响关闭`)
  } catch (e) { err(e) }
  acting.value = null
}
async function ack(row) {
  acting.value = row.id
  try {
    await api.impactAck(props.pid, row.id)
    message.success(`${row.affected_asset_id} 已确认无需修改，covers 已刷齐`)
    load()
  } catch (e) { err(e) }
  acting.value = null
}
async function ignore(row) {
  acting.value = row.id
  try { await api.impactIgnore(props.pid, row.id); load() } catch (e) { err(e) }
  acting.value = null
}
function onDraftChanged() { draftKey.value++; load() }

async function openConfig() {
  const cfg = await api.apifoxServices(props.pid)
  warning.value = cfg.warning || ''
  configRows.value = Object.entries(cfg.services).map(([name, v]) => ({
    name, share_url: v.share_url, password: v.password_set ? '***' : '',
    password_set: v.password_set, encrypted: v.encrypted,
  }))
  if (!configRows.value.length) configRows.value.push({ name: '', share_url: '', password: '' })
  showConfig.value = true
}
async function saveConfig() {
  const bad = configRows.value.find(r => r.name.trim() && !r.share_url?.trim())
  if (bad) { message.error(`服务「${bad.name.trim()}」还没填分享链接，填好再保存`); return }
  const services = {}
  let ignored = 0
  for (const r of configRows.value) {
    if (r.name.trim()) services[r.name.trim()] = { share_url: r.share_url.trim(), password: r.password }
    else ignored++
  }
  savingConfig.value = true
  try {
    const cfg = await api.saveApifoxServices(props.pid, services)
    warning.value = cfg.warning || ''
    serviceNames.value = Object.keys(cfg.services)
    serviceMeta.value = cfg.services
    showConfig.value = false
    message.success(`Apifox 服务配置已保存：${Object.keys(services).length} 个服务${ignored ? `，忽略 ${ignored} 个空行` : ''}`)
  } catch (e) { err(e) }
  savingConfig.value = false
}

const showManual = ref(false), showDeleteManual = ref(false), showConflicts = ref(false)
const manualMode = ref('form'), savingManual = ref(false), deletingManual = ref(false)
const syncConflicts = ref([])
const locationOptions = [{ label: 'body', value: 'body' }, { label: 'query', value: 'query' },
  { label: 'header', value: 'header' }, { label: 'path', value: 'path' },
  { label: 'form（表单）', value: 'form' }, { label: 'multipart（文件上传）', value: 'multipart' }]
const typeOptions = ['string', 'integer', 'number', 'boolean', 'object', 'array', 'file']
const emptyParam = () => ({ name: '', location: 'body', type: 'string', required: false, description: '' })
const emptyField = () => ({ name: '', location: 'body', type: 'string', required: false, description: '' })
const manualForm = ref({ service: '', module: '', method: 'POST', path: '', summary: '',
  params: [emptyParam()], response_fields: [emptyField()], openapi_text: '', original_api_key: '' })
const manualServiceOptions = computed(() =>
  [...new Set([...serviceNames.value, ...modules.value.map(m => m.name)])])
function openManual(row) {
  manualMode.value = 'form'
  if (row?.api_key) {
    const params = [
      ...(row.path_params || []).map(f => ({ name: f.path, location: 'path', type: f.type,
        required: f.required, description: f.description || '' })),
      ...(row.query || []).map(f => ({ name: f.path, location: 'query', type: f.type,
        required: f.required, description: f.description || '' })),
      ...(row.headers || []).map(f => ({ name: f.path, location: 'header', type: f.type,
        required: f.required, description: f.description || '' })),
      ...(row.body_fields || []).map(f => ({ name: f.path,
        location: (row.body_content_type || '').includes('multipart/form-data') ? 'multipart'
          : (row.body_content_type || '').includes('x-www-form-urlencoded') ? 'form' : 'body',
        type: f.format === 'binary' ? 'file' : f.type,
        required: f.required, description: f.description || '' })),
    ]
    manualForm.value = { service: row.service, module: row.module || '', method: row.method,
      path: row.path, summary: row.summary || '',
      params: params.length ? params : [emptyParam()],
      response_fields: (row.response_fields || []).length
        ? row.response_fields.map(f => ({ name: f.path, location: 'body', type: f.type,
            required: f.required, description: f.description || '' }))
        : [emptyField()],
      openapi_text: '', original_api_key: row.api_key }
  } else {
    manualForm.value = { service: selectedService.value || serviceNames.value[0] || '',
      module: selectedModule.value || '', method: 'POST', path: '', summary: '',
      params: [emptyParam()], response_fields: [emptyField()], openapi_text: '',
      original_api_key: '' }
  }
  show.value = false
  showManual.value = true
}
async function saveManual() {
  const f = manualForm.value
  if (!f.service.trim()) { message.error('先填服务名'); return }
  if (manualMode.value === 'form' && !f.path.trim().startsWith('/')) {
    message.error('路径要以 / 开头'); return
  }
  if (manualMode.value === 'paste' && !f.openapi_text.trim()) {
    message.error('先粘贴 OpenAPI 片段'); return
  }
  savingManual.value = true
  try {
    const body = { ...f, openapi_text: manualMode.value === 'paste' ? f.openapi_text : '',
      params: f.params.filter(r => r.name.trim()),
      response_fields: f.response_fields.filter(r => r.name.trim()) }
    const r = f.original_api_key
      ? await api.updateManualContract(props.pid, body)
      : await api.createManualContract(props.pid, body)
    showManual.value = false
    message.success(`手动接口已保存：${r.api_key}`)
    if (r.warning) message.warning(r.warning)
    await load()
  } catch (e) { err(e) }
  savingManual.value = false
}
function askDeleteManual() { showDeleteManual.value = true }
async function deleteManual() {
  deletingManual.value = true
  try {
    await api.deleteManualContract(props.pid, detail.value.api_key)
    message.success(`已删除手动接口：${detail.value.api_key}`)
    showDeleteManual.value = false; show.value = false
    await load()
  } catch (e) { err(e) }
  deletingManual.value = false
}
async function resolveConflict(apiKey, resolution) {
  try {
    const r = await api.resolveManualConflict(props.pid, apiKey, resolution)
    message.success(r.message || `已处理冲突：${apiKey}`)
    syncConflicts.value = syncConflicts.value.filter(c => c.api_key !== apiKey)
    if (!syncConflicts.value.length) showConflicts.value = false
    show.value = false
    await load()
  } catch (e) { err(e) }
}
onMounted(load)
</script>
