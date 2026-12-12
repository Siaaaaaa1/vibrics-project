# Vibrics

**Evaluating, Diagnosing, and Refining Video Generation Pipelines**

[Paper](https://arxiv.org/abs/2612.12662) · [Project page](https://siaaaaaa1.github.io/vibrics-project/) · [Chinese project page](https://siaaaaaa1.github.io/vibrics-project/zh.html) · [Reproduction guide](docs/REPRODUCIBILITY.md) · [BibTeX](CITATION.bib) · [Chinese README](README.zh-CN.md)

Haowen Gao, Haoran Chen, Yuexiang Xie, Can Wang, Shasha Guo, Liang Pang, Xuanrui Lin, Zhaoyang Liu, Yaliang Li, Huawei Shen, Xueqi Cheng

Vibrics freezes a rubric for each request before scoring any candidate. It checks the rewritten prompt, available process records and video to locate missed requirements. Vibrics-Refine uses that evidence to revise the production plan.

[![Figure 11. The initial and Free-form videos miss the finish. Vibrics-Refine shows the runner breaking the tape.](docs/assets/sports-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/#figure-11)

**Figure 11** · [Initial](docs/media/initial.mp4) / [Free-form](docs/media/free-form.mp4) / [Vibrics-Refine](docs/media/refined.mp4). The new plan reserves 9–12 seconds for the finish. The runner crosses the line, but the requested freeze frame is still missing.

### One request, two generators

[![At 9.4 seconds the initial shot is under the bridge on the left. Vibrics-Refine reveals the market on the right.](docs/assets/market-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/#compare)

**“Rise at the end to reveal the whole market.”** At 9.4 s, the [initial LTX 2.5 clip](docs/media/market/initial.mp4) is still under the bridge. The [refined clip](docs/media/market/refined.mp4) has already cleared it and risen above the boats. The [additional HappyWan run](https://siaaaaaa1.github.io/vibrics-project/#happywan) recovers the rise but goes over the bridge. Run `python -m examples.market` to check the five clips and inspect all 18 automated judgments offline.

### Watch all eight comparisons

[Play the gallery](https://siaaaaaa1.github.io/vibrics-project/#compare) · [Solo dance](https://siaaaaaa1.github.io/vibrics-project/#solo-dance) · [Wildflowers](https://siaaaaaa1.github.io/vibrics-project/#wildflowers) · [Into orbit](https://siaaaaaa1.github.io/vibrics-project/#into-orbit) · [Ash Walker](https://siaaaaaa1.github.io/vibrics-project/#ash-walker) · [Waterfall](https://siaaaaaa1.github.io/vibrics-project/#waterfall)

**Play all** runs through eight synchronized pairs in 100 seconds. Choose **Free-form** on the left for either LTX 2.5 example. Open **Request and diagnosis** for the original clips, plans and automated checks where available. Run `python -m examples.gallery` to verify the 18 original clips offline.

## Try the paper case

Use Python 3.11+ from the repository root. Open `docs/index.html` locally for synchronized playback, or verify the three clips and inspect the published scores offline.

```sh
python -m examples.sprint
```

For a fresh evaluation on Linux, macOS or WSL, install FFmpeg and FFprobe and set `DASHSCOPE_API_KEY`. The following command sends media to paid models. It builds one rubric, evaluates all three videos, compares them in both orders and proposes a revised plan for the initial video.

```sh
python -m pip install -r requirements.txt
python -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial
```

See `runs/sprint/order/scores.csv` and `runs/sprint/refinement/production_plan.json`. To generate and re-evaluate a new video, add a [generator adapter](docs/USAGE.md#generator-adapter). The [case manifest](examples/sprint.json) uses English translations and the archived English refinement prompt. New runs can differ from the paper.

## Paper results

| Experiment | Vibrics | Comparison |
| --- | --- | --- |
| [Table 2](docs/data/alignment.csv) · Ordering accuracy on 120 requests | **74.68%** Holistic · 73.99% Utility | 66.43% VideoArgus |
| [Table 4](docs/data/refinement.csv) · First-place share in 120 five-way sets | **54.38%** Vibrics-Refine | 17.08% VISTA |

Vibrics-Bench crosses 240 requests with five prompt sources and five generators for 6,000 videos. [Explore the 25 pipelines](docs/data/pipelines.csv). This release covers seven requests and includes evaluation code and reported tables. The six [HappyWan comparisons](docs/USAGE.md#happywan-demo) are separate from the paper results. Full benchmark media, raw expert annotations and generation backends are separate inputs.

[Usage](docs/USAGE.md) · [Citation](CITATION.cff) · [Software license](LICENSE) · [Dataset terms](DATASET_LICENSE.md) · [Third-party notices](NOTICE)
