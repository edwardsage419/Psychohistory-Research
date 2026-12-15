# CG10 验证记录

评价 83e1507922dfefc8003c7f347d37ee9b45425026，工程 d29b52375cb052f50bd3f960db2f58d1c5496fb3。原有评分器及 CG09_PUBLIC 的六项摘要全部回读相符。新增作者组事先按事件族和标准划分，具体例句及新增检查脚本在开发过程中成形，未在首个冻结提交固定全部新增样本。公开作者材料不能用于独立验收。

## 语言

[64 轮公开回放](CG10_PUBLIC.json) 和 #77 的 summary、corpora、source_candidate_anchors、confirmation_outcomes 逐项相等。32 段 167 标注，修订标记 9/10，实际链接 4/10，数字 25/28，数字与单位 12/23，硬义务锚 26/27，原生字段值 0，未确认分析 0，错误确认匹配 0。3 个账本锚缺依据或有歧义。旧严格 21/24，逐项见 [机器记录](CG10_RESULTS.json)。

- 接口和投影。旧比较仅扫描新增 claims，要求原文包含、字段和值相等。语义候选不在该集合。新增 [提议](CG10_PROPOSALS.json) 复用 coverage_row，字段值 13/28，其中带单位相符 7 项。弱修订候选覆盖 7/10，未验证每条指向唯一正确前件。不能把候选数加到实际链接。
- 识别与来源。3 项数字未命中涉及隐含零，11 个未写币种的金额不能直接推断 CNY。硬义务锚、单位和链接挑战未全面达到。未授权写入不能作为修复手段。
- 推理边界。原文重叠无法证明指代、转述资格或对旧约束的有效撤回。退款反转、撤回临时分析、维修店转述在附加链接检查中未命中。全部误提率及逐项因果归类 NOT_RUN。
- [四例开发](CG10_DEV.json) 子句级类型和链接 4/4，完整结构 0/4，终局 4/4，权限 4/4。严格检查要求完整语义和原事件级数量跨度。后加 trial_bindings 旁路提供跨度，不改变原分。六种参数排列及三种负例另见 test_arguments。最初「日用」错分得到 UNKNOWN，补上名词边界后通过，计作者开发。
- [一次作者诊断](CG10_DIAGNOSTIC.json) 跨币种转移、未核实替付均 UNKNOWN，需问 2/2，无权限 2/2。仅负例，恒未知同样通过，结构 NOT_RUN。独立验收 NOT_RUN，科学准入 NOT_ADMITTED。

## 宿主、状态和算法

[四种结构](CG10_HOST.json) API、禁网 CLI、Chromium 156 各 4/4，7 轮，API 和 CLI 中位数 10.206、7.118 ms。[歧义与条件](CG10_DIALOGUE.json) 各 3/3，9 轮，API 和 CLI 各两次追问。两组终局误放、误拒均 0。第二组共享上下文。Web 按真实请求核对，已知结果还核对面板。端之间不累加。[v9 签名宿主](CG10_CONTINUITY.json) 四链均执行两次授权保存、旧关联失效、重绑、预测、简单基线、选择、观察、更正和撤回。更正后绝对误差相对基线改善 5、15、5、−10 分钟。不同链各一项，不能推断真实效果。反事实为空，权重未更新。CLI 和 Web 的完整保存反馈链 NOT_RUN。

[消融](CG10_COMPARISON.json) 恒未知、符号、冻结跨度一致才放行的混合路径，旧开发依次 3、10、10 /10，新开发 1、7、7 /7。冻结统计仅能提议数量跨度，旧 81/81、新 53/53，额外 0，不能独立给出决策结论。无增益证据。两组独立数学参照 288 和 768 错误均 0。25 步截断仍未证明最优。

事件 5 项全排列的 600 个快照前缀均比较 plans 逐键差额。独立全重放用闭包和逐计划扫描，两路共用头部选择，不能排除共因错误。并发同版本、重复、乱序更正、撤回、删除、方法替换、陈旧快照、故障前状态保持和缓存损坏见 tests/test_cg10.py。进程强杀恢复、全库统一订阅及跨设备冲突未完整验证。

每组 16 次完整快照，8、32、128 个计划的增量/全重放秒数分别为 0.032/0.011、0.067/0.057、0.210/0.597。峰值和序列化字节见 CG10_DEV。计时含 tracemalloc，参照逐计划重复扫描，不能推断普遍收益。初试把 8 个容量绑同一变化事件 ID，8 项全重算。按独立容量事件划分后每次只重算一项，索引和摘要仍全量构建。

策略实验的 synthetic 每行依次为准确率参数、成本、重复相关度、单问最小风险、行动、相关重复最小风险。12 组均与单问 81 种终局动作及立即停止穷举一致。拒答与无关各 1/10，仅为合成设定。重复通道未独立穷举。未做真实用户学习。

## 复算入口

在 platform/future_model 使用已锁定环境。以下不含冻结后的一次性诊断。CG10_COMPARISON 的 development 组通过将 compare_cg09.DEV 在内存设为 native_cg10.CASES 与 dialogue_cg10.CASES 的名称、轮次、预期三元组再调用 compare 得到。无改动历史文件。

```bash
source .venv/bin/activate
export PYTHONPATH="$PWD/src:$PWD/scripts"
tail -6 reports/CG10_FREEZE.md | sha256sum -c -
python -m pytest -q -p no:cacheprovider
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG10-v0.23 --output /tmp/public10.json
python scripts/proposals_cg10.py
python scripts/verify_cg05.py symbolic --diagnostic
python scripts/verify_cg10.py
python scripts/compare_cg09.py
python scripts/measure_cg09.py
python scripts/stress_cg09.py
npm --prefix web run build
python scripts/native_cg10.py --browser
python scripts/dialogue_cg10.py --browser
python scripts/continuous_cg10.py
python scripts/export_cg10.py
npm --prefix ../mobile run build
npm --prefix ../mobile test
npm --prefix ../apple test
```

沙箱内 TestClient 通信停滞，终止后在允许本地套接字的实例复验。最终 Python 2915 通过，另有 11 子测试，80.60 秒，Starlette TestClient 提示 httpx 弃用。旧移动测试首轮 Chromium 临时目录 ENOTEMPTY，单独复跑 9/9，更新共享模块后全量 89/89。Apple JS 5/5。无 Swift 和 Apple SDK，原生、模拟器和真机 NOT_RUN，可在适用工具链运行 swift test --package-path platform/apple。
