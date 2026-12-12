# Vibrics: Evaluating, Diagnosing, and Refining Video Generation Pipelines

[论文](https://arxiv.org/abs/2612.12662) · [中文网页](https://siaaaaaa1.github.io/vibrics-project/zh.html) · [英文网页](https://siaaaaaa1.github.io/vibrics-project/) · [复现指南](docs/REPRODUCIBILITY.md) · [引用](CITATION.bib) · [English README](README.md)

[Hugging Face 合集](https://huggingface.co/collections/gaohaowen/vibrics) · [论文讨论页](https://huggingface.co/papers/2612.12662) · [视频对比 Space](https://huggingface.co/spaces/gaohaowen/Vibrics) · [Vibrics-Bench 数据预览](https://huggingface.co/datasets/gaohaowen/Vibrics-Bench)

Haowen Gao, Haoran Chen, Yuexiang Xie, Can Wang, Shasha Guo, Liang Pang, Xuanrui Lin, Zhaoyang Liu, Yaliang Li, Huawei Shen, Xueqi Cheng

Vibrics 根据原始需求和参考材料制定评分标准，在查看候选视频进行评分前冻结标准。它对照改写后的提示词、可用过程记录和成片，定位需求在哪一步丢失。Vibrics-Refine 再据此调整拍摄计划和提示词。

[![图 11。初始视频和自由改写版本都缺少冲线动作，Vibrics-Refine 补回了冲线。](docs/assets/sports-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/zh.html#figure-11)

**图 11** · [初始视频](docs/media/initial.mp4) / [自由改写](docs/media/free-form.mp4) / [Vibrics-Refine](docs/media/refined.mp4)。新计划为冲线留出第 9–12 秒。成片补回了冲线动作，结尾仍未按要求定格。

### 同一个要求，两个生成器

[![第 9.4 秒，左侧初版还在桥下，右侧改进版已经升高，展现了水上市场全景。](docs/assets/market-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/zh.html#market-reveal)

**“结尾时升高镜头，展现整个市场。”** 第 9.4 秒，[LTX 2.5 初版](docs/media/market/initial.mp4)还在桥下，[改进版](docs/media/market/refined.mp4)已经穿过拱桥，升到船队上方。[HappyWan 补充演示](https://siaaaaaa1.github.io/vibrics-project/zh.html#happywan)也恢复了升高镜头的动作，但飞过了桥面。运行 `python -m examples.market` 可离线核验五段视频，查看全部 18 项自动评测结果。

### [观看全部八组对比](https://siaaaaaa1.github.io/vibrics-project/zh.html#compare)

**HappyWan** · [现代舞](https://siaaaaaa1.github.io/vibrics-project/zh.html#solo-dance) · [花海与蜜蜂](https://siaaaaaa1.github.io/vibrics-project/zh.html#wildflowers) · [太空探索](https://siaaaaaa1.github.io/vibrics-project/zh.html#into-orbit) · [游戏预告片](https://siaaaaaa1.github.io/vibrics-project/zh.html#ash-walker) · [瀑布监测](https://siaaaaaa1.github.io/vibrics-project/zh.html#waterfall) · [市场航拍](https://siaaaaaa1.github.io/vibrics-project/zh.html#happywan)

**LTX 2.5** · [市场全景](https://siaaaaaa1.github.io/vibrics-project/zh.html#market-reveal) · [短跑冲线](https://siaaaaaa1.github.io/vibrics-project/zh.html#figure-11)

点击 **连续播放** 可在 100 秒内连续观看八组同步对比。两组 LTX 2.5 案例还可在左侧切换到 **自由改写**。展开 **请求与诊断** 可查看请求、诊断和原片，HappyWan 案例还提供分镜计划与逐项评测。运行 `python -m examples.gallery` 可离线核验 18 条原片。

点击页眉或视频区的 **English** 可原地切换语言。使用 `python -m tools.build_html --language zh` 可以导出包含全部视频和插图的单文件 `Vibrics-zh.html`。

## 运行论文案例

在仓库根目录使用 Python 3.11 或更新版本。直接打开 `docs/zh.html` 可以同步播放视频。下面的命令可以离线校验三段视频，并查看论文报告的分数。

```sh
python -m examples.sprint
```

要重新评测，请在 Linux、macOS 或 WSL 中安装 FFmpeg 和 FFprobe，并设置环境变量 `DASHSCOPE_API_KEY`。以下命令会把媒体发送给付费模型，生成并冻结一份评分标准，逐项评估三段视频，以正反两种顺序比较候选，并为初始视频生成改进计划。

```sh
python -m pip install -r requirements.txt
python -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial
```

排序见 `runs/sprint/order/scores.csv`，改进计划见 `runs/sprint/refinement/production_plan.json`。配合[生成器适配器](docs/USAGE.md#generator-adapter)可生成新视频并用原标准复评。[案例清单](examples/sprint.json)使用英文翻译、节译及归档中的英文改进提示词，新运行结果可能与论文有差异。

## 论文结果

| 实验 | Vibrics | 对照 |
| --- | --- | --- |
| [表 2](docs/data/alignment.csv) · 120 个请求上的排序准确率 | **74.68%** 整体排序 · 73.99% 综合效用 | 66.43% VideoArgus |
| [表 4](docs/data/refinement.csv) · 120 组五路对比的专家首选率 | **54.38%** Vibrics-Refine | 17.08% VISTA |

## Vibrics-Bench

[浏览基准](https://siaaaaaa1.github.io/vibrics-project/zh.html#benchmark) · [16 条英文请求样例](docs/data/requests.csv) · [表 9 分布](docs/data/composition.csv) · [25 条流水线的结果](docs/data/pipelines.csv)

**240 条请求**覆盖 15 个视频制作场景和 8 种输入类型。其中 92 条仅使用文本，148 条带有参考材料。例如，有的用户要求一镜到底穿过花海，有的要求只用原片中的俯拍镜头重新剪辑城市风光。

| 任务 | 请求数 | 样例 |
| --- | ---: | --- |
| 直接生成 | 182 | 画出三角形和圆，分别标注面积公式。 |
| 剪辑与合成 | 38 | 将雪山航拍素材、指定鼓点和古诗词字幕合成短片。 |
| 效果增强 | 20 | 镜头飞越北京，在运镜途中加入国风滤镜。 |

每条请求由 Direct、Structured Skill、SCMAPR、VPO 和 APE 分别提供一版提示词，每版都交给 5 个生成器。生成的 **25 条视频共用一套预先冻结的评分标准**。固定生成器可以比较不同改写方法，固定提示词可以比较不同生成器。两位专家在不知道流水线身份的情况下，独立评价了其中 120 条请求对应的视频。

本仓库提供论文表格、请求样例和 **7 条请求对应的 18 段视频**。六组 [HappyWan 对比](docs/USAGE.md#happywan-demo)在投稿后生成，未计入基准的 6,000 条视频。完整素材、原始专家标注和生成器后端需另行提供。

[使用说明](docs/USAGE.md) · [引用信息](CITATION.cff) · [软件许可](LICENSE) · [数据条款](DATASET_LICENSE.md) · [第三方声明](NOTICE)
