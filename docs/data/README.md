# Reported results

The result tables below transcribe [Vibrics, arXiv:2612.12662v1](https://arxiv.org/abs/2612.12662v1) at its displayed precision. Blank fields are unavailable or inapplicable.

| File | Source | Units |
| --- | --- | --- |
| [alignment.csv](alignment.csv) | Table 2 | Correlations × 100 and ordering accuracy in percent |
| [refinement.csv](refinement.csv) | Table 4 | Mean rank, first-place share in percent, structured scores, VBench and VideoScore2 |
| [pipelines.csv](pipelines.csv) | Tables 16 and 17 | Structured, holistic and expert scores on a 0–100 scale |
| [sprint.csv](sprint.csv) | Figure 11 and accompanying text | Structured scores on a 0–100 scale and four selected outcomes |

The 120 expert-rated requests are a subset of the full 240. Expert ratings are available only for the subset. The paper abbreviates Structured Skill as Skill.

Run `python -m tools.build_site_data` after editing a CSV to refresh the offline page. Run `python -m tools.build_download` after changing code or assets.

## Benchmark composition and requests

[composition.csv](composition.csv) records all 33 shares from Table 9. Counts come from the request inventory. Each of the three request dimensions (input type, scenario and action) totals 240. The attached media rows count 172 reference items across 148 requests. These include repeated uses of a file. The input type describes the whole request and is distinct from the type of an individual attachment.

[requests.csv](requests.csv) provides 16 English requests from the bilingual edition. The website uses their corresponding Chinese texts in the Chinese view. Join each request category's `example_id` to `id` to inspect one example. An example can represent several categories. Titles are display labels. Referenced files are outside the sample CSV.

## Additional case files in the full repository

- `market.json` lists three archived APE / LTX 2.5 clips for the floating market request and their SHA-256 hashes.
- `happywan.json` contains a supplementary run on the same English request. Scores are on a 0–1 scale. The results are automated judgments from two new videos and are separate from all CSVs above.
- `happywan-rubric.json` preserves the 18 criteria and Craft dimensions used for both videos. See the [run instructions](../USAGE.md#happywan-demo).
- The `stage`, `flowers`, `space`, `ash` and `falls` files pair each supplementary run with its own `-rubric.json`. Each manifest includes clip paths, prompts, settings, checksums and judgments.
- `gallery.json` gives the order, timestamps and viewing notes. After editing it or a case manifest, use `python -m examples.gallery --build` in the full repository to refresh `docs/assets/cases.js`.
