# 2026-12-21 原始研究报告归档

来源：当日对应工作流最新一条完整报告；正文中的未同步、未回读等描述指报告生成当时。本次仅恢复归档并执行下述独立脚本，不改变原科学证据等级。部分交互展示已转写为普通文本。

## D轨科研交付｜2026年12月21日

研究编号：`D3_STATISTICAL_UNCERTAINTY_V01`、`D1_GSD_BATCH_17700_18600`

执行状态：`PARTIAL`  
科学准入：`NOT_ADMITTED`

**本轮完成此前积压的816组统计不确定性动态实验，全部符合独立区间判断参照。同时新增处理25个真实中文句段、643个词元。**

本轮主要成果是建立统计版本、调查类型、数据舍入误差与推断范围的联合判断机制，避免职业决策系统将不确定的就业变化解释为确定趋势。

## 一、D3统计不确定性联合实验

研究问题：统计显著性门槛发生变化，或者观测值存在舍入误差时，系统能否保留正确的不确定性状态。

独立参照：BLS官方统计门槛及区间端点数学判断。

本轮重新检索并核验2026年1月9日与12月4日发布的官方就业报告。

| 调查类型 | 1月报告门槛 | 12月报告门槛 |
|---|---:|---:|
| CPS家庭调查 | 60万人 | 65万人 |
| CES企业调查 | 13.6万人 | 12.2万人 |

BLS最新报告继续采用上述12月统计门槛，并明确两种调查的统计对象与抽样误差存在差异。

### 实际动态实验结果

| 项目 | 观察 |
|:--|--:|
| 联合参数实验 | 816 |
| 参照一致 | 816/816 |
| 边界不确定 | 20 |
| 无依据推断拒绝 | 612 |

实验空间包含两个统计版本、两种调查类型、17个观测值、三种舍入精度、两种推断对象及两种数据可比性状态。

\[
N=2\times2\times17\times3\times2\times2
=816
\]

结果分布：UP 45、DOWN 45、INSIDE 94、BOUNDARY 20、UNKNOWN 612。

### 新增判断机制

设公布的就业变化为 \(d\)，舍入精度为 \(q\)，统计参考门槛为 \(T\)。

观测值的保守区间为：

\[
L=d-\frac q2,\qquad U=d+\frac q2
\]

判断规则：

\[
S=
\begin{cases}
\mathrm{UP},&L>T\\
\mathrm{DOWN},&U<-T\\
\mathrm{INSIDE},&L>-T,\ U<T\\
\mathrm{BOUNDARY},&\text{其他情况}
\end{cases}
\]

若统计版本不可比较，或者直接要求由群体统计推断个人成功概率，则返回`UNKNOWN`。

### 真实数据应用

2026年12月4日发布的BLS报告显示，11月非农就业岗位减少6000个。当前CES参考门槛为12.2万个岗位。

按该参考门槛构造近似90%置信区间：

\[
-6000\pm122000
\]

\[
CI\approx[-128000,116000]
\]

区间包含零，无法确认就业岗位出现显著下降。

这项机制可以防止系统仅凭就业数据的正负变化，直接生成离职、转行或求职成功率判断。

## 二、完整动态复算底稿

以下为本轮实际执行的原创计算程序。

```javascript
// 单位：千人或千个岗位
const T = {
  old: {CPS:600, CES:136},
  new: {CPS:650, CES:122}
};

let n=0, bad=0, counts={};

for(const v of Object.keys(T))
for(const s of Object.keys(T[v]))
for(const d of [
  -700,-650,-649,-620,-136,-130,
  -122,-6,0,6,122,130,136,
  620,649,650,700
])
for(const q of [0,1,10])
for(const target of ["group","individual"])
for(const compatible of [true,false]) {

  const t=T[v][s];
  const lo=d-q/2;
  const hi=d+q/2;

  const got =
    target==="individual" || !compatible
      ? "UNKNOWN"
      : lo>t ? "UP"
      : hi< -t ? "DOWN"
      : lo> -t && hi<t ? "INSIDE"
      : "BOUNDARY";

  const ref =
    target==="individual" || !compatible
      ? "UNKNOWN"
      : Math.min(lo,hi)>t ? "UP"
      : Math.max(lo,hi)<-t ? "DOWN"
      : Math.max(
          Math.abs(lo),Math.abs(hi)
        )<t ? "INSIDE"
      : "BOUNDARY";

  n++;
  bad+=Number(got!==ref);
  counts[got]=(counts[got]||0)+1;
}

console.log({n,bad,counts});
```

实际工具输出：

```json
{
  "n": 816,
  "bad": 0,
  "counts": {
    "DOWN": 45,
    "UNKNOWN": 612,
    "INSIDE": 94,
    "UP": 45,
    "BOUNDARY": 20
  }
}
```

**证据限制：** 候选与参照采用数学等价的区间表达式，能够验证有限参数空间内的逻辑一致性。尚未验证自然语言参数识别、真实预测校准或统计模型的外部预测能力。

本轮自主采用严格不等式处理门槛相等的情况，将其保留为`BOUNDARY`。由于BLS公布的是近似参考门槛，该保守策略仍需结合具体统计序列的标准误差进一步验证。

消费者：职业决策模型、外部统计知识接入、证据版本管理及不确定性推理模块。

## 三、D1真实语料新增批次

实际读取固定版本`r2.17`第17700至18600行，排除此前已处理的625号及以前句段。

| 来源ID | 词元 | NUM | 时间候选 |
|---|---:|---:|---:|
| train-s626 | 48 | 2 | 0 |
| train-s627 | 21 | 1 | 0 |
| train-s628 | 28 | 1 | 0 |
| train-s629 | 17 | 1 | 1 |
| train-s630 | 20 | 0 | 0 |
| train-s631 | 8 | 0 | 0 |
| train-s632 | 68 | 5 | 0 |
| train-s633 | 24 | 2 | 0 |
| train-s634 | 54 | 2 | 0 |
| train-s635 | 18 | 0 | 0 |
| train-s636 | 13 | 3 | 3 |
| train-s637 | 9 | 1 | 0 |
| train-s638 | 15 | 1 | 0 |
| train-s639 | 64 | 6 | 3 |
| train-s640 | 22 | 1 | 0 |
| train-s641 | 43 | 1 | 0 |
| train-s642 | 34 | 0 | 0 |
| train-s643 | 12 | 2 | 1 |
| train-s644 | 10 | 1 | 1 |
| train-s645 | 12 | 0 | 0 |
| train-s646 | 15 | 0 | 0 |
| train-s647 | 32 | 0 | 0 |
| train-s648 | 12 | 0 | 0 |
| train-s649 | 14 | 1 | 0 |
| train-s650 | 30 | 0 | 0 |
| **合计** | **643** | **31** | **9** |

实际工具输出：

```json
{
  "unique_ids": 25,
  "tokens": 643,
  "unicode_matches": 643,
  "NUM": 31,
  "time_candidates": 9,
  "revision_candidates": 0,
  "non_whitespace_gaps": 0
}
```

文件Blob：`9aec4ae103fb5b7218f637afd686caf3b587a8e6`。

来源：[UD Chinese GSD r2.17训练集](https://github.com/UniversalDependencies/UD_Chinese-GSD/blob/r2.17/zh_gsd-ud-train.conllu)。

本轮实际单独读取许可文件，确认CC BY-SA 4.0许可声明。

首个工具操作执行6条合成平行身份记录，集合交集与逐条检测均识别出泄漏身份`g`，另检出1条重复记录及1条空身份记录。

本轮复用此前已交付的Unicode跨度核验程序，将来源ID过滤阈值更新为625。历史全局去重仍未闭合，新增独立真实语料准入计数为0。

## 四、科研收据

| 证据类别 | 本轮状态 |
|---|---|
| D3独立动态实验 | 816/816 |
| D3最新官方统计来源 | 已核验 |
| D1真实语料处理 | 25句、643词元 |
| Unicode跨度复核 | 643/643 |
| 新增独立真实语料准入 | 0 |
| 作者工程运行 | NOT_RUN |
| 真实个人决策使用 | NOT_RUN |
| 真机及D4跨环境验证 | NOT_RUN |
| AGENTS.md读取 | 成功 |
| 远端写入及回读 | NOT_RUN |
| 新增付费 | 0 |
| 额度消耗 | 未知 |

## 五、未完成事项及下一游标

本轮取得有效的统计不确定性研究增量，完成此前积压的D3联合动态实验。

实际读取项目最新`main`分支的AGENTS.md成功，确认正式v3.2及既有科研治理要求继续适用。但尚未完成最新HEAD、授权归档目录和目标文件冲突核验，未实际调用远端写入。同步门禁仍未闭合，不能归因为工具故障。原创动态计算底稿已完整保留于正文。

下一主项：`D2_OBJECT_LIFECYCLE_V10`，执行负金额、非法数值类型、身份伪造、完整响应回执及同步屏障下的并行事务验证。

备用项：`D3_REVISION_PROPAGATION_V01`，利用BLS实际就业数据修订记录，验证历史统计更新后旧决策结论失效、重新计算及来源版本追踪机制。

D1读取游标更新至18600行附近，已处理来源ID截至`train-s650`。

未启动Codex、训练模型、修改生产代码、合并PR或部署，未接触V轨独立留出。科学准入保持`NOT_ADMITTED`。

### 整合时核验来源

BLS 2026-01-09 正式存档 https://www.bls.gov/news.release/archives/empsit_01092026.htm 及 2026-12-04 正式报告 https://www.bls.gov/news.release/empsit.htm （核验日 2026-12-21；固定 PDF https://www.bls.gov/news.release/archives/empsit_12042026.pdf ）。本次实际检查 FAQ 及抽样误差说明，确认两版门槛及 11 月非农变化。仅归档原创公式和统计摘要。

GSD 同版本同 blob 复读并单独核验 LICENSE.txt（blob 9af2e0b2f73cf29fe1f60cb6376b176d9c2ba846），重算 25 个句段、643 个词元、31 个 NUM、643 个 Unicode 字符序列匹配、0 个非空白遗漏。原报告时间候选与修订候选标签及全局去重未重算或独立准入。保存派生计数和复算脚本，未再分发语料文本。

## 本次整合复算

原始原创计算底稿另存为 `replay.js`。整合运行版本：v24.24.0；Python 3.12.16；3.55.0。实际退出码 0；输出如下。

```text
{
  n: 816,
  bad: 0,
  counts: { DOWN: 45, UNKNOWN: 612, INSIDE: 94, UP: 45, BOUNDARY: 20 }
}
```
