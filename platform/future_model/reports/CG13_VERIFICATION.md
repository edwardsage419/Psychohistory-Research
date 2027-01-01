# CG13 复验与证据边界

2027-01-01 单一候选，工程状态 **PARTIAL / NOT_ADMITTED**。所有者在当前对话明确授权 CG13。仅供审查，不合并、不部署。工程范围固定在手动轨 169368c6ea97e1d0c55f2eb9d1f61dec00ee676f 的 CG13/CODEX_TASK.md。候选从 Draft #80 的 8e7fd992002f62cb8156053fb45e0737a717e849 分出。治理 main 5c72340f11930af54949be4b593030b5d42c6e51，按 main 的 AGENTS、正式 v3.3 与继承规程、START_HERE 所列合同和 N 轨 E 交接核查。E 仍为初始化。研究依赖头见 receipt.json，未把五轨自报当作归档。未动旧候选、治理分支、研究分支或旧证据。独立回退检出保留。

- [先验冻结](cg13/FREEZE.md) e9206507ab986aab751b922a820d5c465a704c0c。实现冻结 02bef3f4aaa5d65377008352c02bc7d2aebef1ee。后续只补复验脚本与交付材料。
- GitHub 权限和候选已核实，无同名远端分支或 PR。当前 Cloud Linux 会话中使用现有锁定环境执行。云任务列表返回 403 Domain forbidden，未核实云端同目标任务全集、可用额度、环境显示名和 GPT-6.3 Astra High 档位。没有发起第二次云派发、安装依赖、购买、外部推理、训练或付费 CI。无账单证明。
- 仅公开虚构开发输入，禁止据此推断独立有用率或实际收益。任务列出的 0cf6438e 只含 PF34–39。PF40 单列 910e505e 的新增文件，全部先核 SHA-256。原版 Python 3.12.16，本次 3.12.14。PF34 输出与原件仅 Python 版本字段不同，未声称逐字一致。见 [原参考](cg13/pf34_reference.json)、[#80 实跑](cg13/cg12_actual.json)、[候选实跑](cg13/candidate.json) 与 [分离复现](cg13/reproduction.json)。
- 新旧数字同为整数分。完整重放后检查原始试算、明确签名操作与重新打开。#80 的错误快照仍保存原判断和余 100 元，候选标待核，新试算缺 100 元。首次比较两份导出时导出时间不同，复验仅剔除 exported_at，比较其余全部字段和逐字的已验签实体日志。

## 公开开发分母

|诊断|本次实测|范围|
|---|---|---|
|PF34|原版金额和方向 10/20，误放 5，其他错 5。候选 20/20，误放 0|含待收、另列待收、单价与总价各 5|
|PF34 实付|原版 3/3 拒绝改期。候选 3/3 改期并另行保存、重开、再预留成功，另跑未支付控制|固定已执行时段、预测和实付|
|PF35|54 组乘价，5 组歧义，4 条不支持输入。486 组余项中可排 198，冲突 288|逐分钟检查、独立额度、占时和硬承诺|
|PF36|1296 组中够 815、不足 481。原脚本三次重开|按分数复算，候选要求到账退款有原支付，孤立到账声明拒答|
|PF37|144 组中可排 45、不可排 99。错误合池法误放 57|逐账户扣款、去重、忙时和前置|
|PF38|64 组中可排 35、资金短缺 24、前置冲突 5|两天共享余额，09:00–11:00 为明示假设|
|PF39|原模板 3/15，候选显式绑定后 15/15，过期 15、无依据 7 均拒绝。条件余额 60/60|只问有无方案时追问 3/15，问完整集合时 6/15|
|PF40|96/96 集合匹配。无非空 23、唯一 46、两个 25、三个 2。非空见证 102 个、时段 186 个|对每个排程另验工作集合、前置顺序、连续时长、账户、忙时与余量。单窗三目标|
|CG12|API 与离线各 21/21，原 v9 基线一致。排程 243/243，合计加固定窗法错 44|原强表 8 行分配公式复核，243/243 集合相同|
|CG11|原诊断 10/10，历史修订 4/10、词法单位 12/23、原生字段 0/28|历史失败未消除|

[模块复算](cg13/modules.json)、[三入口](cg13/journeys.json)、[回归](cg13/regression.json)、[环境与限制](cg13/receipt.json)。重叠分母不合并。三入口同序输入，比较金额、方向、换卡、折扣修订、追问短答、目标取舍、完整预留与实付历史、退款到账。浏览器经过实际按钮、检查可见金额与窄屏宽度，拒绝环回外请求。新会话重开与新 Desk 实例重开分测。未验证 Mac 或 iPhone 真机。没有真实支付、日历或银行接入。

## 复验命令

在带指定 Git 对象的完整仓库 `platform/future_model` 下使用匹配锁文件的已有环境。公开研究脚本只在临时目录运行，应用不加载研究目录。冻结字节比较要求同版 Python 和 Pydantic。浏览器命令需要已有 Playwright 和 chromium，允许本机套接字。仅用已有依赖。

```bash
export PYTHONPATH=src:scripts PYTHONDONTWRITEBYTECODE=1
export npm_config_offline=true npm_config_update_notifier=false
python scripts/reproduce_cg13.py
python scripts/verify_cg13.py
./Local.command --check
python scripts/journeys_cg13.py --web
python scripts/browser_cg12.py
python scripts/verify_cg12.py
python scripts/check_cg12_sheet.py
python scripts/verify_cg11.py
python -m pytest -q -p no:cacheprovider -o faulthandler_timeout=60
node --test --test-reporter=tap web/tests/*.mjs
(cd ../mobile && node --test --test-reporter=tap tests/*.test.mjs)
npm --prefix ../mobile run build
node --test --test-reporter=tap ../apple/tests/*.mjs
npm --prefix ../apple test
swift test --package-path ../apple
```

初次受限沙箱禁止本机网络套接字，部分测试停滞或失败，已在获准的本机环境重跑。首次三入口脚本把前组删除回执当作首条保存，已改成严格比对两次保存的全部内容。Apple 打包检查缺 esbuild，Swift 未安装，原生测试未运行。未安装新依赖。

## 未达准入与恢复点

独立 V 未取得，未打开题库。资源、规划、反馈每类至少 20 项、总计至少 60 项、有用率至少 70%、硬错放为 0、必要追问中位数至多 1 均待独立评价。强表只复算原有覆盖题族。新题族采用独立算术和时间轴对照，未作真人表格试验。相对强表有用率差至少 10 个百分点、双正确真人配对耗时和重复字段各下降至少 50% 均不可比。无真人配对，不用机器时长代替。下个验证点是同一冻结提交的 Mac 和 Apple 原生试机及独立方隔离评价。回退见 [本机说明](CG13_HANDOFF.md)。
