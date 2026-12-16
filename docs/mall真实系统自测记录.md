# mall 真实系统自测记录（2026-12-15）

对象：macrozheng mall 演示系统，前端 https://www.macrozheng.com/app/ ，
API https://portal-api.macrozheng.com ，公开演示账号 member。
抓包方式：前端 JS bundle 提取接口路径，curl 实测登录与流程。

## 结果
- 抓到并导入接口库 49 个接口（11 模块），项目「mall-商城自测」保留为真实自测资产。
- 完整流程：登录（表单）→首页→商品详情→加购物车→购物车→地址→生成确认单→下单→订单列表。
- 演示环境写操作（加购物车/下单）真实返回 HTTP 200、code=500「演示环境暂无修改权限」，
  无法真下单；生成确认单为只读计算，code=200，payAmount 正常返回。
  用例断言按真实结果写，不假装下单成功。
- 手写对照 AC-0001：9 步 21 断言通过。AI 生成 AC-0003（FC-0002 覆盖 10 验证点）：
  9 步 27 断言通过。两条同批并发执行：登录只真正执行 1 次，另 1 条复用批次缓存。

## 自测发现并修复的平台问题
1. 执行器只会发 JSON，表单登录（x-www-form-urlencoded）400。新增 body_type: form，
   契约记录 body_content_type，手动接口参数可标 form，巡检/生成提示词/门禁同步；
   草案规范化自动补 body_type，步骤字段白名单补 body_type/login（此前被剥掉）。
   （2026-12-16 补同类缺口：multipart/form-data 上传接口对称支持 body_type: multipart，
   无文件字段也真发 multipart，契约保留 format: binary 标识文件字段，手动接口可标
   multipart/file，巡检/门禁/草案规范化/生成提示词同步；本地 HTTP 服务实测，未验真实上传接口。）
2. ac_writer 提示词 f-string 花括号未转义，真实模型一调用 NameError 崩。
3. 长任务句（含「下单」等业务词）被误判为需求粘贴。明确任务指令走任务 Agent。
4. generate_case_for_api 流程型指令逐接口拆多对 FC+AC（9 接口约 36 次模型调用）。
   流程型只产一对多步骤用例；生成循环加取消检查点与进度。
5. 任务链式占位符（{步骤s1产出的功能用例id}、$ref:）不展开；未采纳 FC 草案
   不能作 AC 生成输入。占位符展开到前置步骤草案资产，FC 回退读草案 payload。
6. generate_api_cases 缺 covers 兜底（writer 把验证点写成名称），抽公共 _fix_covers。
7. 断言 compare 用 dict 字面量急切求值，expected=None 时 gt 抛 TypeError 整条 error。
   改惰性分支，不可比返回 False。
8. 批次登录缓存复用不改名：不同用例提取名不同（token_head/tokenHead）时引用不存在。
   按 extract 路径对齐改名。

## 生成质量观察（deepseek）
- 计划理解准确，能发现已有用例并提问是否重复生成。
- writer 漏写：确认单数组 body、cartIds 数组形态、订单列表分页 query；
  靠真实执行失败逐个暴露。契约侧已补数组 body 说明与必填标记。
- 生成耗时：任务计划约 70s，FC 草案约 6min，AC 草案约 12min（含审稿自愈），
  是主要体验成本。
