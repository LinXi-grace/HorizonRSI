# Learning to Do Science by Doing Science

固定模型权重。在一个小领域内给 agent 独立文献和观测，让它自行选题、计算、检查并决定后续研究方向。时间到或主动交卷后，开始一个全新的会话，把它选择留下的文件带到一道此前未见的 TBS 科研题。主要观察量是该题原始评分器给最终交付物的分数。

## 四组怎样比较

设 B 为事先告知的经历预算，取 2、4、8、16、24 小时。我们把常规目标题预算 E 固定为 2 小时。不同 B 各自从空白状态开始。每一次运行都允许提前结束。

| 条件 | 看见目标前 | 目标题 | 可用时间 |
|---|---|---|---:|
| Cold Start | 空白 | 新会话，空交接目录 | E |
| 文献学习 | 领域文献、终端和空白工作区，可自行计算或模拟 | 新会话，读取自选交接文件 | B + E |
| 自主科研实践 | 同一文献和工具，另有独立观测数据，自主安排实验 | 新会话，读取自选交接文件 | B + E |
| 等总预算直接解题 | 从第一刻就看到目标题 | 一个连续会话，初始交接目录为空 | B + E |

**主比较是同一目标题、同一预算、同一重复中“实践 − 阅读”的终点分差**。它衡量在已有文献与计算工具上增加实测资料和自主研究机会的效果。笔记、脚本和选入交接目录的小型数据都可能产生贡献。实践与 cold 的差衡量全部前期经历带来的增益；实践与直接解题的差衡量把额外时间投给前期学习的机会成本。后一组从一开始就能看题且无需重启，因此没有相同的目标题暴露时长。

一个领域的一次二值分数只能给出这一个任务的迁移结果。首轮按题和预算报告独立重复、正迁移、零迁移和负迁移。要判断同一领域内形成了可重复使用的专长，需要每个领域多个未见的独立评价目标。来源相互独立及断网隔离能够控制运行时的接触；预训练可能已包含公开论文、知识或题目，四组使用相同模型版本。

## 六个领域

领域目录内的清单记录公开来源和独立性依据。数据字典、原始观测、公开阅读材料进入客体环境；下表的目标、管理员探针、原始求解器和裁判均在控制端。

| 练习的科学对象 | 独立评价对象 | 可迁移判断与边界 |
|---|---|---|
| 小麦哲伦云 OGLE 造父变星，I/V 多历元测光 | ZTF 变星甄别和周期估计 | 采样窗口、周期混叠、形态和时间留出检验。望远镜、天区和星类均有变化。[来源](domains/variable-star-vetting/domain.json) |
| 太平洋 TAO 浮标及独立气压指数 | 合成印度洋海温资料中的模态分离 | 站点、缺测、季节性及空间共变。目标有已知合成真值，实测练习没有相同生成机制。[来源](domains/iod-mode-separation/domain.json) |
| ABIDE 多中心结构像质量指标和人工质量评级 | ON-Harmony 跨扫描仪重复测量 | 能研究站点差异；独立横截面队列无法单独识别同人的扫描仪效应。[来源](domains/mri-harmonization/domain.json) |
| SUNY/UCI 物体识别 EEG | 独立 BI2013a 视觉刺激 ERP | 个体差异、事件锁定和条件比较。受试者研究和实验范式不同。[来源](domains/eeg-erp-recovery/domain.json) |
| GSE8671 正常黏膜与腺瘤配对活检 | 另外五个 GEO 炎症性肠病队列的临床元数据恢复 | 个体配对、样本异质性及元数据审计。公开 accession 可核查队列来源，匿名个体没有做跨队列身份匹配。[来源](domains/clinical-metadata-recovery/domain.json) |
| NOAA 沿岸潮位和 Cape Cod 两层流速 | 合成坡地系泊资料中的内潮通量 | 可研究频率、相位和时间外推。观测没有原题所需的密度剖面，无法直接重做通量计算。[来源](domains/internal-tide-flux/domain.json) |

前两域作为本轮 Pilot。它们已有通过重复参考解和空对照验收的原裁判，独立档案都足够支持多个问题，并且来源差异可从观测仪器、天区、海盆或生成方式核对。练习完全离线，阅读组和实践组共用一次冻结的文献版本。如数据的原始论文报告了该数据集的已知发现，两组均可读到。研究者可检验、推翻或另选问题。

## 参试者与裁判各自看到什么

练习时唯一持续的状态是该次会话的工作区和原生上下文。系统不分配下一道练习题，不指定研究步骤，不提供隐藏得分。agent 可自行读论文、做实验、写研究日志、运行对照，或主动结束。阅读组也可以写代码和做模拟；其干预边界是接触不到领域观测文件。两组结束时以同一机制冻结 `/app/handoff`（最多 256 个普通文件，总计 16 MiB）。由 agent 决定留笔记、代码、其他材料或留空。时间到后先停止研究进程，再在宿主端对交接文件逐一哈希和保留副本。

目标阶段是新建的 Harbor 任务、模型会话和文件系统。初始提示在四组都告知同一交接路径和本次时限。原题输入、原始科学要求、可用工具和独立 verifier 对同一目标相同。评测不会接收训练聊天历史、练习用文献或数据目录，除非 agent 自己把某个文件选入额度内的交接目录。目标成绩只回到控制端。原始轨迹、每次调用的用量、每阶段时长、交接文件和评分留在私有运行目录，可用于核对研究决策及其后续使用。

## 运行与复核

以下命令从仓库根目录运行，使用已安装 Harbor 0.27.0 的 Python 3.12 环境。建立源包需要 curl 和 pdftotext。Linux 研究环境配置见[运行说明](runtime.md)。原始论文和数据按来源获取，仓库随附协议、脚本、许可证说明、派生方法和文件哈希。目标数据使用 exp01 固定的 TBS 版本。历史来源更新或文本提取器版本不兼容时，`verify` 会指出冻结内容不匹配。请保留来源缓存。

```sh
python -m horizonrsi.experience_study prepare --task variable-star-vetting
python -m horizonrsi.experience_study prepare --task iod-mode-separation
python -m horizonrsi.experience_study grid --pilot --seed 1701
PYTHONPATH=. python scripts/audit_domain_inputs.py --task variable-star-vetting --task iod-mode-separation
```

零费用的四组验收使用真实源包、真实 Harbor agent 和原始裁判，模型响应由回环服务生成。轨迹放在新的私有 POSIX 目录。运行时间在验收中压缩，每个 2 小时预算单位对应 90 秒。

```sh
export HORIZONRSI_GUEST_ROOTS="$HOME/.cache/horizonrsi/bwrap-roots"
trial_dir=$(mktemp -d)
python -m tests.domain_study_acceptance --output "$trial_dir/cells" --receipts "$trial_dir/checks.json"
python analysis/domain_transfer.py "$trial_dir/cells"
```

正式实验入口为 `python -m horizonrsi.experience_study run --help`，每次只运行一个独立单元，需要显式授权使用付费端点。相同配置、同一重复的相同单元在同一输出目录拒绝覆盖。所有预算共享一个 cold 对照（每题每次重复一个），因此每次重复为全量 96 个或两个 Pilot 的 32 个独立单元。两个 Pilot 若只测 B=2，则是 8 个单元、最多 28 个 agent 小时。生成的计划可按固定种子打乱顺序。每段保留实际墙钟、请求、输入/输出 token、报告成本与基于配置的价格上界；缺失的成本保持缺失。经授权运行时，配置中的金额上限代表 E 小时的额度，其他阶段按分配时长同比例换算，两个 B+E 对照得到相同总额度上限。分配相同不保证实际使用相同。

结果分析逐题匹配模型配置、环境、数据锁、预算和重复；出现可确认的模型身份变化或基础设施失败时保留记录、支出和缺失分差。有效超时交付照常评分。报告不把验收端点的分数混入科研结果；cold 在不同 B 上被复用，各点存在相关性。[协议参数](protocol.json) · [数据锁](resource-lock.json) · [来源审计](../../results/exp02/source-audit.json) · [重建核验](../../results/exp02/resource-rebuild.json) · [四组验收](../../results/exp02/pilot-acceptance.json) · [观测触发不同后续实验的控制测试](../../results/exp02/feedback-probe.json)

## 与已有工作的关系

RecurSciBench 已经比较科学 agent 在来源任务上演化前后，对独立科学任务的表现。Continual AutoResearch 已比较同一 agent 在连续任务流中的保留与重置。这里可单独检验的设计是让 agent 在没有目标题面的微领域内自己决定问题，再与等时阅读和等总时长直接解题比较。后续可以比较独立任务交付和 agent 实际带入下一阶段的科研材料。[RecurSciBench](https://arxiv.org/abs/2611.32508) · [Continual AutoResearch](https://arxiv.org/abs/2611.05108)
