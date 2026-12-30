# CG12 工程验证与复算

2026-12-30。PARTIAL，NOT_ADMITTED。面向本地试用，禁止据此合并或部署。[试用与回退](CG12_HANDOFF.md)。

## 身份与边界

- [唯一任务](https://github.com/edwardsage419/Psychohistory-Research/blob/c84b0c97b9ed79bda07116a6869c067d53ad85fe/research/product_first/manual/2026-12-30/CG12/CODEX_TASK.md)由 GitHub 连接和 Git 对象双重核对。EDWARDSAGE419 所有者连接可推送。启动时远端没有同名分支或同目标 PR，可见工具无法列出全部其他云任务。当前 Linux Cloud 实例带项目预置环境，依赖与锁文件相符。状态接口未返回环境显示名，不能另行证明显示名。
- 远端 main 为 5c72340f11930af54949be4b593030b5d42c6e51。核对 AGENTS、正式 v3.3、v3.2、v3.1、同步规程、START_HERE、手动窗口、公开开发例和评价合同。归档指针 7198c38e749e41bad3d8223e94e035132f489a73。原本地 work 为 6b7f92d9，另开工作树。实际工程父提交为 #79 Draft cg11-v024 的 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c，已读 CG11 三份交接、接口和验证记录。旧报告保持原身份。
- 只读核对任务书指定五轨的公开成果。M 30f961bf 的联合硬限制，D 784c7466 的重复范围，T ee8adfef 的拒答，N 1e94c90b 的短答与授权版本，V b8d4aa8a 的未知目标与稳健比较。对应 E_HANDOFF 的实际 N 分支 blob 为 aabd201e56bab7ceb8da2b103fc3c6d4b5af5abf，仍为初始化，未改写。没有读独立题库。
- 手动研究 591820deb601b094c85eddee59205b624e6e458d 到任务提交只增加任务书。核对 PF14–32 合同、PF30–32 工程消费说明和 PF33 公开脚本，PF32 导入收据的72个源文件逐个 SHA-256 匹配，限导入闭包。项目原创机制按本次授权用于同仓工程。没有引入数据集、预训练权重、推理服务或研究目录运行依赖。
- 评价冻结 c0014a4ec3ed80ac8005bb21e2566336f19fecc3，先跑旧 API 再实现。实现冻结 8d18b820f09523721060d49108b1d66cfa20d3c4。交付头由远端 codex/cg12-local-decisions 和 Draft PR 的 head 交叉核对。仅交付证据与复算脚本在实现冻结后补入。提交使用 [skip ci]，未请求远端 CI 或费用。

## 原生路径与计算合同

通过现有认证中间件 POST `/api/v9/decisions/local` 或离线 `PYTHONPATH=src python -m psychohistory.cli --data /绝对路径/试用 local-desk`。CLI 每行一个 JSON 对象，进程内保持会话。首条 `{"op":"open"}`，以后回传最近的 session 和 revision。响应 version 为 cg12/1。Web 与 Swift LocalEngine 共用操作名，既有 v8 连接不改，Swift 新增本机 v9 传输及读写子集，未编译、未接入完整手机界面。

| 操作 | 内容与权限 |
|---|---|
| ask / turn / answer | text。新题、修订、短答。answer 还需当前 question 随机标识。口头同意试算不构成写授权。 |
| plan / grid | plan 为结构化方案。前者入会话，后者独立只读，供公开复算或外部盲测。 |
| grant / resume / close | grant 需要当前会话和 confirm=true，建立原生 DecisionRecords 授权。resume 读取保存版本。close 结束临时会话。 |
| review | action 取 save、reserve、release、report、correct、feedback、withdraw、delete。报告或纠正实付传 name、cash（分），反馈传 name、minutes，撤回传 name。 |
| confirm | 当前 action、review.challenge 和 confirm=true，按原审阅值写入。重发相同最近确认不会重复记账。过期、错操作或异步版本冲突需重新审阅。 |
| export / preview / restore / revoke | 各需独立 confirm=true。preview、restore 接受 backup 原封包，Web 大文件路径为 local/backup。撤销全部授权需当前会话。 |

示例只读排程输入，金额为整数分，时点从本地零时起按分钟计，时段左闭右开。按数组顺序给出独立且不重叠的时期，账户额度按期独立。每笔相同资源只能登记一次，不跨期汇总余额复用。

```json
{"op":"grid","plan":{"currency":"CNY","windows":[{"day":"周六","start":540,"end":720,"funds":{"主卡":50000},"held":{"主卡":10000},"busy":[[600,660]]},{"day":"周日","start":540,"end":720,"funds":{"主卡":50000}}],"jobs":[{"name":"摄影","cash":20000,"minutes":60,"account":"主卡","days":["周六"]},{"name":"装裱","cash":25000,"minutes":120,"account":"主卡","days":["周六","周日"],"after":["摄影"]}]}}
```

- local_intake 复用 semantic_compiler.BOUNDED 与 scalar。事实携带本人陈述范围、原句、量值、单位、候选、来源摘要、轮次和 Unicode 半开跨度。应用单项修改时保留前后字段。元不自动指定 CNY。差额为 max(0, 必留 + 需求 − 可用)，复盘为实绩 − 原计划。只读候选不能证明外部真实。时段语法保存分句证据，结构化输入属于用户声明，未获得所有词法锚定或开放域主体证明。限16轮，每轮2000字符，总量比较最多10项。未支持的表达仍可能误提取，用户必须核对。
- local_schedule 先筛总量。按任务允许日期的笛卡尔积枚举，过滤依赖和每账户净额度，以时长和固定边界的最大公约数离散。每期调用原 decision_joint_schedule，强制覆盖所有任务并保持连续、不重叠、前置完成。最多7期、每期4账户、6个任务、每期12格、4096种分配。最坏枚举为各允许日期数之积，期内另有占用掩码动态规划。超出支持粒度或搜索上限为 UNKNOWN。不是所有任务可拆分，也不对偏好赋权。总量足而忙时居中可无解。
- local_history 在原 personal.entity_log 追加保留命名空间事件，与 main.entity_head 同一签名、授权、BEGIN IMMEDIATE 事务，沿用安全删除及恢复。保存整组快照，预留独立授权。旧现金预留和新预留互斥，未自动导入旧账户或合并不明经济身份。冻结计划不覆盖实付，纠错替换当前视图，撤回投入不撤销支出。原账本缺失或签名错误则拒绝。并发和故障注入覆盖见 tests/test_cg12.py。合成库副本回退见 [migration.json](cg12/migration.json)。无真实客户库或灾害恢复演练。

## 结果与失败

| 分层 | 作者公开检查 | 限制 |
|---|---|---|
| [旧 v9](cg12/base.json) | 三案及其修订、九对表达的 trial 均未知且没有字段，更新后旧路径回放相同 | 旧入口无这些新字段，不能代替新入口指标 |
| [原研究模块](cg12/pf33.json) | PF23 原句9/9、改写0/9。PF28 243/243 | 输出摘要 b133a4a1… 与原脚本一致 |
| [CG12](cg12/results.json) | 新 API 及禁用套接字的真实 CLI 各通过三情节六轮、原句9/9、改写9/9。固定判据下这些完整输入没有额外追问 | 公开开发数字和状态，未证明完整语义或未见有用率 |
| 同一排程族 | 新 API 243/243，148可排、95无解。简单法199/243，错放44。强表243/243，差值0个百分点 | [工作簿](cg12/CG12.xlsx)八行公式结构与穷举指派集合核对 [sheet.json](cg12/sheet.json)，另用预装表格工具重开 xlsx，逐例改值重算，数量与状态243/243。未测 Excel、Numbers 和真人耗时 |
| 历史回放 | 32段64轮167注释，修订4/10，数值单位12/23，原生字段0/28，硬义务26/27，无依据或歧义锚3 | 未改善，不合并分母。CG11 十个诊断的 API、CLI、Chromium 各4个答对、6个保留未知 |
| Web | TypeScript、Vite、协议5/5。Chromium 两次真实服务启动，各11次 POST，三段相连旅程通过，阻止非回环请求 | 新浏览器测试以原首页入口运行。窄屏检查只查横向溢出 |
| 移动及 Apple | mobile 测试89/89，构建通过。Apple 已封装 JS 测试5/5 | npm test 打包一致性因缺 esbuild 失败，Swift 工具链不存在，新增桥接及真机 NOT_RUN |
| 数学回归 | measure_cg09 共288，stress_cg09 共768，误差例0。25步截断分数3，完整解8 | 旧数学题族，不能转写为新入口结果 |

早期阶段授权切换测试5项失败，修复请求版本检查并保留临时试算。新增认证测试首轮误用 httpx 的 Headers.update，已改为显式设置头。未删失败用例。早期旧测试单跑2921项及11个子测试通过。冻结后2939项及11个子测试通过，Starlette 弃用警告1条。专用 workflow=local 入口另测明天采购改价，缺20变余20。总回归见 [运行收据](cg12/receipt.json)。

## 可复现命令

Linux、Python 3.12.14、SQLite、Node 24.22.1、Vite 8.3.8、Chromium 156.0.8078.79、Playwright 1.62.0。仅使用已有环境。以下在 platform/future_model 下执行，项目锁定 Python 和 Web 依赖同试用说明。浏览器脚本需当前解释器可读预置 Playwright。旧版命令须能解析 #79 Git 对象，复算 PF33 另需事先获取指定手动研究提交。单分支克隆可以只读 fetch 该对象。运行产品本身不需要研究分支。

```bash
export PYTHONPATH=src:scripts PYTHONDONTWRITEBYTECODE=1
./Local.command --check
tail -6 reports/CG10_FREEZE.md | sha256sum -c -
python scripts/cg12_base.py
python scripts/reproduce_pf33.py
python scripts/legacy_cg12.py
python scripts/verify_cg12.py
python scripts/check_cg12_sheet.py
python scripts/score_cg12.py <reports/cg12/blind.json
python scripts/browser_cg12.py
python scripts/audit_cg11.py
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG12-v9 --output /tmp/public12.json
python scripts/verify_cg11.py
python scripts/native_cg11.py
python scripts/compare_cg11.py
python scripts/verify_cg10.py
python scripts/measure_cg09.py
python scripts/stress_cg09.py
python -m pytest -q -p no:cacheprovider
node --test web/tests/*.mjs
npm --prefix ../mobile test
npm --prefix ../mobile run build
node --test ../apple/tests/*.mjs
npm --prefix ../apple test
swift test --package-path ../apple
```

## V 轨隔离使用说明

[评分协议](cg12/FREEZE.md)适用于相同信息、工具预算和历史。用 [空白格式](cg12/blind.json) 替换虚构占位行，V 独立预先登记全部匿名 family、R/P/F、answer/clarify/uncertain 和是否变更。每种方法的 methods 对象按 cg11、simple、sheet、candidate 填写。每行仅有 result（success、partial、refused、failed、not_run）、hard 硬义务数、violations 错放数、questions 必要追问数、repeat 重输数、seconds 修改秒、setup 冷启动秒、human 是否真人。缺方法按未运行，未测数值留空或不传。任务去重按匿名情节族拒绝重复，意义近似的去重和完整性由独立保管方负责。禁止传题目、答案和私人文本。工具只向标准输出写聚合。零分母为 null。quota_only 只查数量，隔离身份不会自动升级。

独立留出 NOT_OBTAINED，真人和长期效果 NOT_RUN。三类各20以上共60以上的评价未执行。有用率、硬错放、追问中位数和对强表提升至少10个百分点均未获独立验证。真人正确变更配对0，时间及重输减少至少50%均不可比。公开同题族的0个百分点不支持优势。未启用外部模型、训练、遥测、付费或公开部署。
