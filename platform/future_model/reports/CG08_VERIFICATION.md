# CG08 作者复算与限制

[协议](CG08_FREEZE.md) · [完整评分器](../scripts/verify_cg08.py) · [机器回执](CG08_DEV_REPLAY.json) · [来源](CG08_ASSETS.md)。工程提交 77ec544653744fada9a4472b873f1252b6723531，评分器提交 733ae4d95b6a90ad193bd0c9bded7f95f93920d8。评分器 SHA-256 为 a6d832dc477bbba9c2721336a45e928ee34d01ce3b3a86fe4207e9cb9266bb9b。工程冻结后一次运行作者诊断，未用于调试。无独立验收。

## 分母与结果

|观察项|基线与当前结果|限制|
|---|---|---|
|公开 CG07 完整帧及端到端|基线 30/30、11/12。当前 30/30、12/12。原倒装和被动 4/4|全是公开回归。原失败「约会」不计新泛化|
|CG08 语义开发|12/12 新行，另 1/1 失败回归。合计 13/13 精确任务对、两维绑定、身份集合与标志、局部结果|同一组上关闭扩展的局部图表及 CG07 图表各 7/13，仅比较任务名及两项成本|
|CG08 作者诊断|20/20，结构、两维绑定、单身份集合标志、结论和无权限合取均通过|作者可见。多个句式共享资源问句骨架。未证明全语义义务或复杂作用域覆盖|
|分维结果|开发含回归 26 维，足够14、不足5、未知7。诊断40维，足够19、不足11、未知10。两组逐维均与参考一致，误放0、误拒0|只评资源，非现实行动门槛。CG07 原开发必要追问14/14，原诊断3/3，多余均0。新集未固定独立提问金标，NOT_RUN|
|现金与长期日志|10/10 结余、最大缺口、可行性及权限。8/8 身份和反馈序列断言|后者为一条八步序列。冻结场景不等于60个独立新问题|
|独立数学对照|三期、三任务、112组现金和时长组合，穷举与状态合并各112/112，最优值差0。另测拆分、强制、取消、最晚付款、现金不结转、稳健遗憾|没有大规模最优性外推。新方法仍属作者开发|
|历史回归|CG05 严格 21/24，数值等价22/24。CG06 36/36，闭包512、资源64、机会成本180对照均通过|CG05 旧失败保留，未用放宽评分提高分数|
|主机|Python 3.12.14 基线 2890 + 11 子测试，候选 2903 + 11 子测试。各有一条 Starlette TestClient 弃用警告。64轮公开宿主数组完全同哈希|隔离副本从 44f57931 重跑。首次沙箱本机连接受限，使用允许回环的测试环境完成|
|产品|CG07 API、禁网 CLI、Web 各8/8。CG08 各4/4，覆盖延期、取消、约见、多目标。Chromium 156.0.8078.79 另测长期任务读写、预测、行动、连续更正及撤回|实体 Web 独立冒烟，未把这条计入三个通道。实体 API 同步测试使用 invoke|
|平台|Web 构建通过。移动端基线86/86，候选87/87，Apple JS 3/3，离线包重新生成并一致|Swift、SDK、模拟器、MacBook Air、iPhone 真机均 NOT_RUN。无 Linux 到 iOS 的性能推论|

## 可复算反例与性能

- 期初100，首期支出80，次期支付60，到账50。在付款前到账时结余20、10，缺口0。改到付款后到账，最终10但付款缺40。预计到账不参与。若首期已经透支，次期补入也不修复旧缺口。
- 连续两次改「它」会产生4条路径，身份和合做可行性分歧，至少有一项可行仍成立。重复六次相同改价的64条路径压缩为两个末态。转移预算2时不签发不变量。词格路径数、任务绑定完整、所有自然语言含义完整是不同问题。
- 六期五项可选任务，8000次转移限制，枚举截断见证13分，Python 峰值3854664字节。状态合并探索1974次、合并907次，完整最优14分，峰值302304字节。三、四期均得14分。冷启动三个进程约0.26–0.49秒。性能样本与回归有并行负载，勿据此承诺稳定延时。
- 全量与缓存100次逐对象一致，命中595、未命中105。中位约2.69和2.82毫秒，未见加速。会话外无缓存。1、10、100条实体的两个 SQLite 文件合计36864、36864、86016字节。日志整段重签，写入成本会随历史增长。
- 两个并发预测使用同一预期修订，仅一项提交。子进程在事务中删除两库日志与校验头后直接退出，重开保留原内容。测试同时覆盖丢失内容库后签名恢复、旧备份拒绝、撤权换代和失效计划。CG07 epoch 36组、72次历史重放、72次行动拒绝、36次旧代次拒绝。非断电测试，未证明跨设备恢复。
- T 合成通道用整数概率权重，类别3^4、身份5^4，两个准确率乘两个成本共2824种映射。90%时类别强制风险0.2或0.7，身份1.1或1.6。70%时两种目标强制风险均1.1或1.6。可停时与1取小，代价1.2的精确询问不优。拒答和无关回答各5%。不推断用户行为。
- D 结构化 NUM 元组在清理标点后产生。最小反例「一站」「站一」「一二站」按首字、尾字、两个独立 NUM 标注得到三个不同键。测试片500句、653 NUM、493族，碰撞组2及7句。开发片500句、654 NUM、499族。跨片精确文本重叠0、结构化族重叠1、词性头编号与标签序列重叠1。测试片 NUM 词界与头联合命中330/653，开发355/654。未确定真实事件、时间、文档同源性，未把 UD 用作个人决策监督。

## 复算入口

从 platform/future_model 运行，使用项目锁定环境与本机 Chromium。诊断已公开，此后的运行仅为回归。

```sh
export PYTHONPATH="$PWD/src:$PWD/scripts"
python -m pytest -q -p no:cacheprovider
python scripts/verify_cg07.py
python scripts/verify_cg07.py --diagnostic
python scripts/verify_cg06.py --diagnostic
python scripts/measure_cg07.py
python scripts/verify_cg08.py
python scripts/verify_cg08.py --diagnostic
python scripts/measure_cg08.py
python scripts/epoch_cg07.py
python scripts/research_cg08.py /path/to/UD_Chinese-GSD
python scripts/ud_cg07.py /path/to/UD_Chinese-GSD test
python scripts/ud_cg07.py /path/to/UD_Chinese-GSD dev
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG08-v0.21 --output /tmp/cg08-public.json
npm --prefix web run build
python scripts/native_cg07.py --browser
python scripts/native_cg08.py --browser
python scripts/entities_cg08.py
npm --prefix ../mobile run build
npm --prefix ../mobile test
npm --prefix ../apple test
```
