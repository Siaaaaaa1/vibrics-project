---
license: cc-by-nc-sa-4.0
pretty_name: Vibrics-Bench
tags:
- video-generation
- evaluation
- benchmark
---

# Vibrics-Bench

**Vibrics: Evaluating, Diagnosing, and Refining Video Generation Pipelines**

[Dataset viewer](https://huggingface.co/datasets/gaohaowen/Vibrics-Bench) · [Interactive Space](https://huggingface.co/spaces/gaohaowen/Vibrics) · [Hugging Face paper](https://huggingface.co/papers/2612.12662)

## Dataset availability

[Browse Vibrics-Bench](https://siaaaaaa1.github.io/vibrics-project/#benchmark) · [Paper](https://arxiv.org/abs/2612.12662) · [Request examples](https://siaaaaaa1.github.io/vibrics-project/data/requests.csv) · [Composition](https://siaaaaaa1.github.io/vibrics-project/data/composition.csv)

The project page pairs 16 sample requests with the distribution reported in Table 9. The gallery includes videos for seven requests. Its six [HappyWan comparisons](https://siaaaaaa1.github.io/vibrics-project/#compare) were generated after submission. The full collection of 6,000 videos and expert annotations is outside this software release.

## Dataset description

Vibrics-Bench evaluates complete video generation pipelines against request-specific rubrics frozen before candidate scoring. The paper reports 240 open-ended requests spanning eight input types, crossed with five prompt sources and five generators (25 pipelines per request, 6,000 videos). The requests span 15 scenarios. Of the 240 requests, 92 use text alone and 148 refer to 172 items. Two experts independently assess videos on 120 requests. The benchmark supports requirement-level evaluation, cross-stage diagnosis, and analysis of rewriting and video generation.

- **Prompt sources:** Direct, Structured Skill, SCMAPR, VPO and APE.
- **Video generators:** Wan 2.7, HappyHorse, LTX 2.5, MiniMax-H3 and Seedance.
- **Evaluation:** Fulfillment, Craft, Utility and holistic judgments.

## License

Vibrics-Bench will be released under the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International ([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en)) license, to the extent that we have the rights to license the material. The license permits noncommercial sharing and adaptation with attribution; shared adaptations must use the same or a compatible license. Third-party materials not covered by this license remain subject to their respective terms.

Official legal code: <https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en>.

Retain appropriate attribution, link to the license and indicate changes when applicable. Commercial use is not granted by this license. The original Vibrics software is separately licensed under Apache-2.0; the software license does not apply to this dataset. The official legal code controls over this summary.

## Third-party model licenses and responsible use

LTX-2.5 and MiniMax-H3 (H3) are released under licenses that restrict certain forms of commercial use. We use them only for research evaluation in this study. See the [LTX-2.5 model card](https://huggingface.co/Lightricks/LTX-2.5) and [MiniMax H3 licensing information](https://design.minimax.io/h3). Third-party models and their outputs remain subject to applicable provider terms; this project does not grant rights to third-party models or materials.

The dataset license does not grant any rights in third-party model weights, software, trademarks, or separately licensed materials. Any excluded third-party materials will be identified in the distributable dataset. The reported videos are model-generated and used for research evaluation. Automatic judgments should complement, not replace, human judgment in subjective creative tasks.

## Citation

If you use the licensed dataset, please cite the Vibrics paper.

```bibtex
@misc{gao2026vibrics,
  title         = {{Vibrics}: Evaluating, Diagnosing, and Refining Video Generation Pipelines},
  author        = {Haowen Gao and Haoran Chen and Yuexiang Xie and Can Wang and
                   Shasha Guo and Liang Pang and Xuanrui Lin and Zhaoyang Liu and
                   Yaliang Li and Huawei Shen and Xueqi Cheng},
  year          = {2026},
  eprint        = {2612.12662},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CV},
  url           = {https://arxiv.org/abs/2612.12662}
}
```
