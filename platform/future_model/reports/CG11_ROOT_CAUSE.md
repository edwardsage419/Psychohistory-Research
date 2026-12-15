# CG10 宿主审计
7e25cdb4 上执行 scripts/audit_cg11.py → CG11_BASE.json。按 episode、turn、annotations 顺序定位 32 段 64 轮 167 标注。gold 与 score 对照词法、主体、作用域、比较和原生结果，nodes 关联分句字段、先行候选和原文摘要，fresh 为新增声明。无确认操作，trial 为空，analysis 仅记录有无正式计算。flags 为可重叠断点，非人工因果真值。entity 代理只看 subject 存在，无法证明身份。未找到确定评分器实现错误，数据合同分歧见下。

decision_language.interpret 与 decision_quantities 产生数量，evidence_graph.proposals 按分句交叉绑定角色。decision_conversation 在 _project 之后才生成图，未送入 decision_query.replay。后者的 semantic_compiler 和 portfolio_language 另走文法，semantic_proof.edit_forest 的可能解释不能当已确认修订。event_graph 只消费显式记录。verify_cg10 的完整全等还要求开放语义证明，故 0/4。

159 项无包含原文的新声明，140 项无数值评分。15 项标注至少一个端点缺字段候选，12 项有提议但进不了原生口径（区间两端合计 13/28），原生 0/28。确认隔离合理，缺少独立试算投影则是工程缺口。三处词法未命中是夜班排除两次及没奖，不能把次数一当允许一次。11 个单位失败涉及省略币种，CNY 不能由中文推得。保留 12/23。修订代理 4/10 只检查非空链接。六处缺失分别涉及退款反转、选项撤销、条件取消、硬约束降级、许可撤销、转述报价。分句共享二元词不足以证明前件，尤其许可不能作为可计算事实。角色与条件代理另有 2、1 项缺失。选用受限文法、按维度连接、独立读视图和显式依赖，不回写声明。
