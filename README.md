# 模型规模与多轮测试反馈对代码自我修复的影响

本仓库收录深度学习课程报告 V15 对应的 C3 实验代码、原始输出和评分结果。

深度学习课程设计，2026 年秋季。这里保存本次独立运行的输入、模型输出、测试结果和重放程序。与此前 1.5B 试验使用同一个题库。本次每个模型重新生成初稿，统一采用要求从头实现的改写指令。没有把此前允许原样保留的复查分支混进统计。

## 先看结果

- 双击仓库中的「逐题回放.html」即可离线查看，各次改动用加减号标出。默认是 1.5B 的 N10，切换第 1、2、3 轮比较。还可查看 1.5B 的 S03、3B 的 N01 与 S10。这个页面只展示数据，不运行模型返回的程序。
- results/summary.csv 按模型、分支和轮次报告隐藏全对题数、通过用例、相对初稿和上一轮的增减、曾经通过和最终失去的题数。gain_ids、loss_ids 相对上一轮。
- results/paired.csv 记录 C 对 B、C 对 D、D 对 B 的逐题胜负与双侧精确 McNemar 检验。没有不一致题时表中按约定写 p=1，报告用横线标明没有可供检验的胜负。未进行多重比较校正，解释限于探索性分析。
- results/policies.csv 回放三种策略，fixed 直接用末轮，first_visible 从初稿起选第一份可见全过的程序，无合格程序时用末轮，first_visible_or_initial 在无合格程序时回退初稿。误接受的分母是被选中且可见测试全过的版本数。
- results/validity.csv 分解两套测试均通过、仅一套通过与两套均未通过。false_accepts.csv 展开每条路径中可见全过而隐藏有误的情况。初稿是共享的，因此在逐路径文件中出现三次。
- results/trajectories.csv 按题列出 4 个版本的可见与隐藏得分、早停轮次和相应成绩。categories.csv 分类别，common.csv 限制为所有模型初稿均失败的同一批题。counts.csv 提供实际解码、复用、达到长度上限与词元统计。
- 各模型的 *-scores.csv 每份有 360 个版本，*-cases.csv 每份有 5,400 条判定。案例编号从 1 开始，case 对应 tasks.json 中相应 split 内的次序。可通过 size + uid 连接原始记录，例 N10-C2。
- raw/ 中各档的 .jsonl 保存提示、原始输出、抽取代码、可见结果和缓存来源，.meta.json 保存系统提示、环境与每轮开销。每轮耗时包括批量推理、可见测试和记录，不宜用作纯解码速度。

## 只复核记录，不下载模型

在仓库根目录运行以下命令。使用 Python 3.12，以下命令只使用标准库。若本机已有 python3.12，可用它替换每行的 uv run --no-project --python 3.12 python。

```sh
uv run --no-project --python 3.12 python -B audit_numbers.py
uv run --no-project --python 3.12 python -B audit_strings.py
uv run --no-project --python 3.12 python -B audit_lists.py
uv run --no-project --python 3.12 python -B verify.py
```

三个 audit 脚本不调用题库参考函数。verify.py 核对题库哈希、模型版本、提示来源、复用记录、逐例判定、所有汇总与选择规则，不执行生成的程序。不要添加 -O，断言是检查的一部分。

## 重新执行已归档的候选代码

实测环境为 macOS Apple Silicon、CPython 3.12.13。使用 Unix 的 resource 与 signal 模块。执行器检查抽象语法树、内置函数列表与超时，仍不能视作安全沙箱。只在可控环境中使用已检查的数据。可将以下标准库步骤放在无网络的隔离环境中进行。不要把未经审查的任意外来代码交给 worker.py。

```sh
uv run --no-project --python 3.12 python -B grade.py --out recheck
uv run --no-project --python 3.12 python -B analyze.py --out recheck
uv run --no-project --python 3.12 python -B verify.py --results recheck
uv run --no-project --python 3.12 python -B reader.py replay.html --results recheck
```

grade.py 先校验 36 道题的参考答案和缺陷函数，再按记录重建提示，重放可见测试并与存档比对，最后从候选代码计算隐藏成绩。执行时按题号和完整代码去重，统计时按版本还原。遇到可见结果不一致时会停止并给出版本标识，请检查版本、超时和运行环境。recheck 是新目录，不覆盖原始 results。

## 重新推理

本步骤需要支持 Metal 的 Apple Silicon 电脑、uv 和 curl。requirements.txt 固定实验用版本。四个模型文件合计 7,213,505,359 字节，仓库不含权重。每个模型权重、配置和词表分别从 models.json 对应的 Hugging Face 提交下载并通过哈希验证。各档共享同一套 Python 依赖。

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -B download.py weights
for size in 0.5 1.5 3 7
do
  HF_HUB_OFFLINE=1 .venv/bin/python -B bench.py "$size" weights rerun || exit 1
done
.venv/bin/python -B grade.py --raw rerun --out rerun-results
.venv/bin/python -B analyze.py --raw rerun --out rerun-results
.venv/bin/python -B verify.py --raw rerun --results rerun-results
.venv/bin/python -B reader.py rerun.html --raw rerun --results rerun-results
```

只复现一个规模时，可在 download.py weights 后加 1.5，单独执行 bench.py 1.5 weights rerun，并在 grade.py、analyze.py 和 verify.py 的上述命令末尾加 1.5。生成单模型查看页时，reader.py 末尾加 --sizes 1.5。已存在的同名生成记录会阻止覆盖，下一次运行请指定新目录。指令微调模型使用贪心解码，同一提示只实际推理一次。不同芯片、批次或算子版本的浮点误差可能改变选词和整个后续轨迹。

## 本次推理的分批安排

默认预填充批量为 8，解码并发上限为 32。7B 最后一轮因本机内存压力中断过一次，在已完成且原样保存的 R0、R1、R2 共 252 条记录上恢复，最后一轮改用预填充批量 2、解码并发上限 16、96 MiB 复用缓存上限和 5 GiB Metal 驻留上限。模型、提示、解码方法、输出长度与评分协议均未改变。同一轮中断前未完成归档的计算不纳入统计。当前 bench.py 从头运行时也会在 7B 最后一轮使用这一配置。只有当 7B 已完成前 3 个阶段且末轮还没有写入任何一行时，才可以用 --resume-7-r3 选项恢复。

## 设计和计数口径

原题来自本项目自建题库，共 36 题。A0 对应初稿 R0，B 不给反馈，D 只给可见通过数，C 给出通过数和失败输入、期望值、实际值。每档模型每题一份初稿、三个分支各三轮，合计 1,440 条记录和 21,600 条按版本展开的测试结果。每轮仅用当前分支上一版，提示构造见 core.py。相同模型遇到相同提示时引用第一次的输出，cached_from 为原始记录标识。每档的输入、输出词元成本按实际解码见 counts.csv，输出词元包含生成的停止标记。回放策略比较的 requests 和词元数按该策略单独运行、无缓存的逻辑请求累计，包含初稿。回放不再调用模型。

每个版本的隐藏全对指标只看 12 个隐藏输入，独立可见测试用于反馈和选择。执行失败、无法载入、修改输入、格式不符都可能导致得分降低。题库任务是人为选择的，不能直接代表真实仓库。报告中的跨模型合计仅汇总模型与题目组合，不据此假定 144 个独立问题。

OpenAI Codex 辅助构题、脚本实现、核验、分析和写作。模型来源为 Qwen2.5-Coder-Instruct，量化发布者为 MLX Community。完整书目见详解版报告。
