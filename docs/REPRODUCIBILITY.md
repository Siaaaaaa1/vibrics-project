# Reproducing Vibrics

[Paper](https://arxiv.org/abs/2612.12662) · [Usage](USAGE.md) · [Reported tables](data/README.md)

## One request, three videos

The [Figure 11 manifest](../examples/sprint.json) contains the APE / LTX 2.5 sports case. The three MP4 files retain their original audiovisual streams. The request is translated into English. Initial and Free-form prompts are abridged English translations. The Vibrics-Refine prompt is the archived English text. Source paths, credentials and service receipts are omitted.

| Goal | Run from the project root |
| --- | --- |
| Verify video hashes and view reported scores | `python -m examples.sprint` |
| Exercise scoring and diagnosis with synthetic decisions | `python -m examples.offline_demo --out runs/demo` |
| Evaluate the three clips and revise the initial plan | `python -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial` |
| Generate and score a new video | Append `--generator-command /path/to/adapter` to the previous command |

The first two commands run offline. For the second, install the Python dependencies. The last two use hosted models and require [setup](USAGE.md). An evaluation run creates a fresh rubric and judgments. Translations, model revisions and sampling may affect new scores. The Figure 11 case illustrates the method. It cannot establish benchmark-level performance.

## Floating market

In the full repository, `python -m examples.market` verifies all five videos for request `q_traj_005`. Three come from the APE / LTX 2.5 refinement experiment. The other two are a [supplementary HappyWan demonstration](USAGE.md#happywan-demo) created after submission. Direct uses the English request verbatim. Vibrics-Refine uses the compiled plan. Both calls requested 10 seconds, 720p, 16:9 and audio, with no seed control. Independent sampling can affect the outcome.

The manifest in `docs/data/happywan.json` contains the prompts, plan and automated judgments. Both videos were assessed with the same frozen criteria. The public rubric has a new checksum because provider receipts were removed. Its criteria and Craft dimensions are unchanged. Each video has 241 frames at 24 fps, so both miss the strict duration check by one frame. These judgments do not enter the paper tables. Frame review at 8.4 seconds shows the refined camera rising above the bridge. The automated R011 pass for the underpass is incorrect. R008 has insufficient evidence, so refined Fulfillment and Utility are unresolved.

## Supplementary comparisons

The gallery includes five other English requests from Vibrics-Bench. Each pair compares the original request with a prompt compiled from a timed plan after evaluation of the first video. Both clips use the same HappyWan settings and the same frozen rubric. Each generation is an independent draw. The saved prompts, criteria and original videos let readers inspect individual outcomes. These runs are separate from the paper tables.

For the dance example, open `docs/index.html#solo-dance` and compare 12.0 s with 13.1 s. The extended pose and final hold pass in the revised video. The judge could not establish the exact timing of the lighting change. To evaluate the existing pair again, use `python vibrics.py evaluate docs/data/stage.json --out runs/stage-eval` after following the [setup instructions](USAGE.md). This calls paid models.

## Paper configuration

| Stage | Default model or operation | Source |
| --- | --- | --- |
| Rubric proposal and review | Qwen3.8-Max and DeepSeek-V4.1-Flash propose independently. DeepSeek merges and reviews. | [rubric.py](../rubric.py) |
| Evidence and scoring | Qwen3.8-Flash for localization, text and Craft. DeepSeek-V4.1-Flash for visual criteria. Qwen3.8-Omni-Flash for audio. FFprobe for delivery checks. | [evaluation.py](../evaluation.py) |
| Holistic comparison | DeepSeek-V4.1-Flash with audiovisual observations from Qwen3.8-Omni-Flash. Compare both presentation orders and adjudicate disagreements. | [order_review](../order_review/) |
| Refinement | Qwen3.8-Flash revises the timed plan. A generator adapter can render the new prompt. | [refinement.py](../refinement.py) |

Fulfillment averages applicable request-specific video criteria. Craft averages normalized aspects within each dimension and then across dimensions. Utility is `0.5 F + 0.5 C`. Prompt and process findings inform diagnosis only. Holistic ratings integrate evidence about the viewing experience independently of that arithmetic.

## Expert ordering · Tables 2 and 13

The strongest ordering configuration is **DeepSeek comparative ordering** (74.68%). The raw overall rating and the hybrid verifier are distinct rows in Table 13. In a new run, use `comparison_rank` (lower is better) for ordering and `final_score` for the overall rating. The hybrid verifier is outside this implementation.

For each request use one row per unique video and expert, with higher predictions indicating better performance. To test ordering from CLI outputs use negative comparison rank. For Pearson correlation use the original continuous prediction values. Expert overall ratings are elicited directly. Exclude expert ties and count prediction ties as incorrect on strict expert pairs.

```sh
python -m tools.alignment examples/paired_scores.csv
```

The sample is synthetic. Supply `task_id,expert,candidate_id,prediction,rating` for your own study. The output gives correlations and accuracies as fractions. Multiply by 100 for Table 2 units. The `average` field follows Appendix B.3, averaging valid expert comparisons within requests first. The `mean_expert_accuracy` field gives the equal-weight mean of expert-specific accuracies. These can differ when an expert gives all candidates in a request the same rating.

## Five-way refinement · Table 4

The paper uses 300 initial videos from 20 requests, five prompt sources and three generators. For each initial video the five methods each generate one candidate with a shared generator, settings and candidate seed. The initial video is excluded from the expert ranking. Two experts rank the five regenerated videos in each of 120 sets.

```sh
python -m tools.refinement_ranks examples/rankings.csv
```

Replace the synthetic ballots with `set_id,expert,method,rank`. Smaller ranks are better. Ties share the mean occupied rank and split first-place credit. Both experts have equal weight. The paper reports 54.38% first-place share and 2.09 mean rank for Vibrics-Refine. The automatic F/C/U columns use complete matched sets and external metrics cover all 300 sets.

Full reruns require the benchmark inputs, archived rubrics, candidate media and process records, expert ratings and ballots, baseline implementations, generation backends and model access. The [CSV files](data/) contain published values. None of the live evaluation commands reads those values as predictions.
