# Vibrics

**Evaluating, Diagnosing, and Refining Video Generation Pipelines**

[Paper](https://arxiv.org/abs/2612.12662) · [Project page](https://siaaaaaa1.github.io/vibrics-project/) · [Chinese project page](https://siaaaaaa1.github.io/vibrics-project/zh.html) · [Reproduction guide](docs/REPRODUCIBILITY.md) · [BibTeX](CITATION.bib) · [Chinese README](README.zh-CN.md)

[Hugging Face collection](https://huggingface.co/collections/gaohaowen/vibrics) · [Paper on Hugging Face](https://huggingface.co/papers/2612.12662) · [Interactive Space](https://huggingface.co/spaces/gaohaowen/Vibrics) · [Vibrics-Bench preview](https://huggingface.co/datasets/gaohaowen/Vibrics-Bench)

Haowen Gao, Haoran Chen, Yuexiang Xie, Can Wang, Shasha Guo, Liang Pang, Xuanrui Lin, Zhaoyang Liu, Yaliang Li, Huawei Shen, Xueqi Cheng

Vibrics freezes a rubric for each request before scoring any candidate. It checks the rewritten prompt, available process records and video to locate missed requirements. Vibrics-Refine uses that evidence to revise the production plan.

[![Figure 11. The initial and Free-form videos miss the finish. Vibrics-Refine shows the runner breaking the tape.](docs/assets/sports-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/#figure-11)

**Figure 11** · [Initial](docs/media/initial.mp4) / [Free-form](docs/media/free-form.mp4) / [Vibrics-Refine](docs/media/refined.mp4). The new plan reserves 9–12 seconds for the finish. The runner crosses the line, but the requested freeze frame is still missing.

### One request, two generators

[![At 9.4 seconds the initial shot is under the bridge on the left. Vibrics-Refine reveals the market on the right.](docs/assets/market-comparison.webp)](https://siaaaaaa1.github.io/vibrics-project/#market-reveal)

**“Rise at the end to reveal the whole market.”** At 9.4 s, the [initial LTX 2.5 clip](docs/media/market/initial.mp4) is still under the bridge. The [refined clip](docs/media/market/refined.mp4) has already cleared it and risen above the boats. The [additional HappyWan run](https://siaaaaaa1.github.io/vibrics-project/#happywan) recovers the rise but goes over the bridge. Run `python -m examples.market` to check the five clips and inspect all 18 automated judgments offline.

### [Watch all eight comparisons](https://siaaaaaa1.github.io/vibrics-project/#compare)

**HappyWan** · [Solo dance](https://siaaaaaa1.github.io/vibrics-project/#solo-dance) · [Wildflowers](https://siaaaaaa1.github.io/vibrics-project/#wildflowers) · [Into orbit](https://siaaaaaa1.github.io/vibrics-project/#into-orbit) · [Ash Walker](https://siaaaaaa1.github.io/vibrics-project/#ash-walker) · [Waterfall](https://siaaaaaa1.github.io/vibrics-project/#waterfall) · [Market flight](https://siaaaaaa1.github.io/vibrics-project/#happywan)

**LTX 2.5** · [Market reveal](https://siaaaaaa1.github.io/vibrics-project/#market-reveal) · [Finish line](https://siaaaaaa1.github.io/vibrics-project/#figure-11)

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

## Vibrics-Bench

[Browse the benchmark](https://siaaaaaa1.github.io/vibrics-project/#benchmark) · [16 sample requests](docs/data/requests.csv) · [Table 9](docs/data/composition.csv) · [All 25 pipelines](docs/data/pipelines.csv)

The **240 requests** span 15 production scenarios and eight input types. Of these, 92 use text alone and 148 include references. For example, one request asks for a continuous flight through flowers. Another asks an editor to recut aerial footage using only shots from the original clip.

| Task | Requests | Example |
| --- | ---: | --- |
| Direct generation | 182 | Draw a triangle and a circle with their area formulas. |
| Editing or compositing | 38 | Combine a snowy aerial shot with a supplied drumbeat and poetry captions. |
| Effect enhancement | 20 | Introduce a traditional Chinese visual style partway through a camera move over Beijing. |

For each request, Direct, Structured Skill, SCMAPR, VPO and APE each supply one prompt to all five generators. The resulting **25 videos share one frozen rubric**. Hold a generator fixed to compare rewrites, or hold a prompt fixed to compare generators. Two experts independently rated videos for 120 requests with pipeline identities hidden.

This repository includes paper tables, sample requests and **18 clips for seven requests**. The six [HappyWan comparisons](docs/USAGE.md#happywan-demo) were generated after submission and are separate from the 6,000 benchmark videos. The full media collection, raw expert annotations and generator backends are outside this release.

[Usage](docs/USAGE.md) · [Citation](CITATION.cff) · [Software license](LICENSE) · [Dataset terms](DATASET_LICENSE.md) · [Third-party notices](NOTICE)
