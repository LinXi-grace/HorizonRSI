# HorizonRSI 第一阶段与已有研究的重合度

检索日期为 2026-11-30。**广义问题已有直接先例。** 科研 agent 能否利用更多时间、连续实践能否胜过重复采样、迭代引导能否改变交付质量，这三个问题分别已有实验，有些工作已经同时回答其中两个。查到的公开论文和实现中，尚未发现完整复用下面这项实验的工作：在预先筛过必要计算负担的跨学科 TBS 题上，固定同一单 agent 和工具，独立随机分配明确告知的 2/4/8/16/24 小时预算，与一段可自由采纳的科研迭代指令交叉，只在冻结最终交付后使用原生 verifier。这个结论限于可核查的公开材料。

| 工作 | 已经做了什么 | 对 HorizonRSI 的影响 |
|---|---|---|
| EdgeBench，2026，§2.3、§3、§5.2 | 134 道题涵盖科学发现等六类任务，约 38,000 小时交互；12 小时轨迹按中间时点统计历次提交的最好成绩。另在 17 题上真正比较连续 12 小时和 6 次各 2 小时的独立尝试，前者均分 43.0，后者 36.1。中途可以提交给 judge 获取反馈。 | **研究动机最接近。** 它已有等时长经验累积对照，比我们的两个 prompt 更能识别累积经验相对于重采样的价值。我们的主要差别在最终评分不可见，以及短预算会从一开始改变计划并允许提前交卷。[原文及实验](https://arxiv.org/html/2607.05155#S5.SS2) |
| On the Clock，2026，§3–4 | 在五个 MLE-Bench Lite 竞赛及游戏上研究真实墙钟、提示预算、时钟和强制截止，另做 RL。一个竞赛的仅提示条件给 8、15、60 分钟，平均实际只用约 10–13 分钟。 | **时间干预最接近。** 明示预算、用时利用率、时钟和测最终质量已有先例；长时多科学领域和同一时钟下仅改科研指导是增量。[原文与实验表](https://arxiv.org/html/2610.10833v1) |
| PaperBench，2025，BasicAgent / IterativeAgent | 看到模型过早结束，作者提供逐步迭代提示并移除提前结束能力；延长运行的一个分析在同一 36 小时运行上按小时保存，再给多个时点评分。 | 已经测过研究任务上的迭代引导。我们两组都保留提前结束权，最终成绩可因错误的末轮修订而下降；每个预算有独立运行。[原论文](https://cdn.openai.com/papers/22265bac-3191-44e5-b057-7aaacd8e90cd/paperbench.pdf) |
| AgentTime，2026，公开代码和轨迹 | 200 个任务、18 个基准，每题分别提出短、长工作时长要求，包含 4 道 PaperBench 复现题和 12 道 CORE-Bench。PaperBench 页给出以原评分器计分的说明；主要考查接近指定用时，所要求的时间因任务和模型变化。 | **跨基准的独立短长预算也已有公开实现。** 我们奖励在截止前完成的端点质量，提早完成可以是成功策略。固定跨模型的预算梯度，可估计 prompt 与时间的交互。[方法及数据](https://agenttimebench.com/) · [PaperBench 子集](https://agenttimebench.com/benchmarks/paperbench/) · [代码](https://github.com/michaelofengenden/agenttimebench) |
| RE-Bench，2024；MLE-bench，2024 | 前者研究七种 ML 研发环境和不同总工时，最佳成绩涉及多次独立试验的时间分配。后者 §3.4 将 AIDE 从 24 小时扩到 100 小时，也把可搜索节点数扩大十倍，按小时给最佳候选评分。 | 单次连续运行、独立尝试次数、总资源是三个不同变量。固定算法和其他上限并记录实际消耗，时间效应才有清晰含义。[RE-Bench](https://arxiv.org/html/2411.15114) · [MLE-bench §3.4](https://arxiv.org/html/2410.07095#S3.SS4) |
| ScienceFlow；ML-Master 2.0；Scaling Discovery Requires Forgetting，2026 | 分别研究恢复与重规划、分层经验缓存、丢弃部分历史后从最优候选重新开始。最后一篇尤其强调长期累积可能使候选修改越来越相似。 | 跨轮经验和持续实验已有定向方法。我们的第二条件估计通用指导语的整体效果，无法单独识别写笔记、保留历史或修正策略的各自贡献。[ScienceFlow](https://arxiv.org/html/2608.14354v1) · [ML-Master 2.0](https://arxiv.org/html/2601.10402v1) · [Forgetting](https://arxiv.org/abs/2610.20563) |
| Autonomous Science Bench，2026 | 六个来自论文的跨学科实验任务，agent 选择一批实验、得到测量，再据此修改下一轮决策；末端分别评价实测发现与对未测样本的预测。 | 有限预算下利用科学反馈，已有相当直接的科学实验。它操纵实验机会，我们操纵完成既定工作流的物理时间。[论文 v2](https://arxiv.org/abs/2610.18449v2) |
| Terminal-Bench-Science 及其移植 | 官方首发 70 题、五个领域，以最终产物的任务测试评分。NVIDIA NeMo Gym 也已发布固定版本、区分 agent 与 verifier 镜像的 TBS 适配。 | 复用任务和原生 verifier 已是成熟工程。HorizonRSI 贡献应归于受控干预、计算筛查和产出可追溯性。[官方发布](https://www.tbench.ai/news/terminal-bench-science-0-1) · [TBS 实现](https://github.com/harbor-framework/terminal-bench-science) · [NeMo 实现](https://github.com/NVIDIA-NeMo/Gym/blob/main/benchmarks/terminal_bench_science/README.md) |

## 值得回答的问题

**当科学 agent 看不到裁判分数时，一段通用的迭代指导，能否提高额外研究时间带来的最终收益？** 比较同一任务内两组从短到长预算的得分变化。这个交互可能为零，也可能为负。特别值得追踪两种情况：长预算时提前找到并交付可靠解；长预算时继续修改却损坏原来正确的结果。只画历史最高分会抹掉第二种。

隐藏终评是本实验的共同环境。若将来想声称“去掉裁判反馈导致收益变化”，需要在同一批任务另设可看裁判反馈组；跨论文比较不能识别这项因果效应。

两组都有同样的持久工作区。两组都有机会学习，给予指令后得分差异可归于这段指导引起的行为变化。主张“经验累积本身带来收益”需要额外的等预算清空经验或独立重启对照，EdgeBench 已给出可借鉴的设计。第一阶段的得分也衡量指定科研任务的完成质量，对自主选题、同行评审或跨任务能力增长的推广需要另外的证据。

## 检索范围与复查入口

组合检索 benchmark 名与 wall-clock、independent time budgets、agent time awareness、test-time scaling、iterative agent、scientific discovery、environment learning、best-of-k、persistent memory。对 arXiv 和作者论文、官方项目页及 GitHub 实现核对评分时间点、运行独立性、是否可提前交付、是否给分数反馈和预算单位。进一步从相关文献的时间干预、记忆消融和参考工作反查。这个筛查无法排除未公开项目、未索引稿件或名称不同的近作。
