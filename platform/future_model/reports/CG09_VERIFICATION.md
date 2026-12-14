# CG09 工程验证

评价 b277e5b78ba36ad24c60c123a86dd6d81880a8be，工程 af88af24a542a1aeafdf20d1fc0d966da2549d40。[冻结协议](CG09_FREEZE.md) 和 [评分器](../scripts/verify_cg09.py) 自冻结无修改，评分器 SHA256 40c0891fa4dcf2a00633abb7e9f4f67bcc898e655f5603a4448f8da8789418e6。作者材料公开，NOT_ADMITTED。

|观察|实测|边界|
|---|---|---|
|[CG08 隔离宿主](CG09_BASE_HOST.json) → [CG09](CG09_HOST.json)|各 23 轮，API、禁网 CLI、Chromium 156 各 3/10 → 10/10。旧版全 UNKNOWN。API/CLI 展示追问23→3。新 API 中位29.0ms，CLI 19.4ms|10 条共享首句。浏览器已知结论核对面板与响应，UNKNOWN 核对响应。各端不相加|
|[开发](CG09_DEV.json)、[作者诊断](CG09_DIAGNOSTIC.json)|10/10、4/4，误放误拒均0。末轮按 UNKNOWN 代理需问，3/3 和2/2，多余0|诊断冻结后一次。未评真实追问效用。用户选择或现实支付无资格|
|[公开64轮](CG09_PUBLIC.json)|32段167标注，修订标记7→9/10，修订链接仍4/10，条件锚4/4、他人归属锚4/4。硬锚26/27，数字25/28，有单位同时命中12/23，原生字段值命中0，错误确认匹配0，账本歧义或无依据锚3|新增 L03.2、S13.2 为复核候选。S12.2 维修店转述不自动替换。S10.2 撤销强制的语句未作有效硬条件。11个金额未写币种，不补猜。硬义务全部误提、完整结构和作用域独立金标 NOT_RUN|
|[竞争方案](CG09_COMPARISON.json)|恒未知3/10，符号10/10，额外要求冻结模型与符号数量跨度一致的混合10/10。fusion 命中81/81个显式数量跨度，额外0|补充诊断，重复首句计入，模型无独立决策头。两次缓存回放与无缓存对象相等，不能证明加速|
|[穷举](CG09_MATH.json)、[补充反例](CG09_STRESS.json)|288 组最大差0，1368步、180次现金剪枝。补充768组误差0，8492步、1425次剪枝。两组峰值32640、108022字节，约0.17、2.20秒|后者另含十项等价任务。限25步见证3、上界10，最优未知。限20000步实际450步、合并236次，最优8。资源为并行负载下 Python tracemalloc，非设备承诺|
|[连续场景](CG09_CONTINUITY.json)|职业、学习、生活预算各经过 FAIL、UNKNOWN、PASS、FAIL、PASS。原预测50，观察57更正55，误差5，旧绑定失效，撤回后复盘不可见|同一骨架三种任务名。v9 invoke，未在全部端重复长期链。没有真实行动或反事实|
|历史及平台|Python 3.12.14 全量2911项及11子测试通过，Starlette 弃用警告1。CG08 13和20行，CG07 30和12行均过。CG06 36/36，CG05 严格仍21/24。Web 构建通过，移动88/88，Apple JS 4/4|初次沙箱阻止回环与浏览器，补齐锁定工具并用允许回环的本机环境复测。Swift、SDK、模拟器及硬件 NOT_RUN|

## 复算

从 platform/future_model 使用仓库锁定环境及本机 Chromium。一次诊断已公开，此后仅回归。原 JS 研究脚本由 research_cg09.py 校验内容摘要后复算。

```sh
export PYTHONPATH="$PWD/src:$PWD/scripts"
python -m pytest -q -p no:cacheprovider
python scripts/verify_cg09.py
python scripts/measure_cg09.py
python scripts/stress_cg09.py
python scripts/compare_cg09.py
python scripts/continuous_cg09.py
python scripts/research_cg09.py
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG09-v0.22 --output /tmp/public09.json
npm --prefix web run build
python scripts/native_cg09.py --browser
python scripts/export_cg09.py
npm --prefix ../mobile run build
npm --prefix ../mobile test
npm --prefix ../apple test
```

基线将 624ba06c 的 platform/future_model 下 src、scripts、data、contracts、models 解至隔离副本。在其 web/dist 放置相同前端构建。令 OLD 指向副本的 platform/future_model，在当前工程运行 `PYTHONPATH="$OLD/src:$OLD/scripts:$PWD/scripts" python -m baseline_cg09 --browser`。旧评分器复算见 [CG08](CG08_VERIFICATION.md)。
