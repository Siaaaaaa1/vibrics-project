# Running Vibrics

Use Python 3.11+ on Linux, macOS or WSL. Run commands from the project root. The case viewer needs only Python. Evaluation also needs the Python dependencies, FFmpeg with libx264 and MP3 support, FFprobe, and access to the [listed models](REPRODUCIBILITY.md#paper-configuration).

```sh
python -m examples.sprint
python -m pip install -r requirements.txt
python -m examples.offline_demo --out runs/demo
python -m unittest discover -s tests
```

## Evaluate a request

Set `DASHSCOPE_API_KEY` in your environment. Live runs send the request, references and candidate evidence to DashScope and may incur charges. Use only material you can share with the provider. Hosted model availability and revisions depend on your account. Decisions use the Responses API by default. If your account supports Chat Completions for these models, set `VIBRICS_DECISION_API=chat` to use that interface instead.

```sh
python -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial
```

This builds a rubric, scores the clips, compares them and proposes a new plan. Omit `--refine initial` to stop after ordering. Use `--workers 2` to limit concurrent criterion calls. Existing outputs resume an unchanged run. Choose a fresh directory when inputs, models or code change.

| File inside the run | Contents |
| --- | --- |
| `rubric/standard.json` | Frozen criteria, evidence requirements, Craft dimensions and input hashes |
| `evaluation/evaluation.json` | Candidate IDs mapped to scores and detailed reports |
| `scored.json` | Manifest linked to the frozen rubric and reports for reuse |
| `order/scores.csv` | Overall rating, comparative rank, reasoning and uncertainty |
| `refinement/production_plan.json` | Timeline and revised prompt |
| `refinement/comparison.json` | Per-criterion outcomes and score changes after regeneration with an adapter |

## Custom videos

Use one manifest per request. File paths are relative to the manifest. The output directory is relative to the shell. Provide distinct candidate IDs and one copy of each video for ordering. Use a separate directory for each request.

```json
{
  "task_id": "display",
  "request": "Show a dark display lighting up.",
  "references": [],
  "candidates": [
    {
      "id": "a",
      "video": "a.mp4",
      "prompt": "A dark display lights up after one second.",
      "generator": {"name": "my-generator", "settings": {"duration_s": 2}, "seed": 42}
    },
    {"id": "b", "video": "b.mp4", "prompt": "A screen shines brightly."}
  ]
}
```

Add `process` for available execution traces and `construction_videos` at the top level for independent rubric examples. Keep these examples disjoint from all scored candidates. The pipeline checks optional video `sha256` fields and rejects duplicate clips before model calls. It builds its own rubric and report paths. To reuse an existing rubric, use the individual commands below.

Native references include text, images, audio and video. For PDF, office documents or AIFF run `python -m tools.prepare_references request.json --out prepared` before evaluation. PDF needs Poppler and office files need LibreOffice. Use `prepared/manifest.json` for all subsequent steps.

## Individual stages

The bundled display example has two synthetic clips. The first command generates them locally. The remaining commands call hosted models.

```sh
python -m examples.prepare_demo
python vibrics.py rubric examples/request.json --out examples/runs/rubric
python vibrics.py evaluate examples/request.json --out examples/runs/evaluation
python vibrics.py order examples/request.json --out examples/runs/order
python vibrics.py refine examples/request.json --out examples/runs/refine --candidate demo
```

For other manifests set `standard` to the saved rubric and each candidate's `report` to its evaluation file, as in [request.json](../examples/request.json). An unavailable prompt or process trace limits diagnosis. A required element missing from a video counts as a failure. Insufficient evidence leaves the affected structured score unresolved (`null`). Structured scores use 0–1, holistic ratings use 0–10 and smaller comparison ranks are better.

## Generator adapter

The plan is the default endpoint of refinement. To render and evaluate a new video, supply an executable.

```sh
python -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial \
  --generator-command /path/to/adapter
```

The adapter receives two arguments, the path to `generation_input.json` and the target MP4 path. Read `prompt`, `generator` (name, settings, integer seed) and `references`. Render with those settings and exit nonzero on failure. The optional `generator.candidate_seed` fixes the shared regeneration seed across methods. It defaults to the initial seed. For an API without seed control, explicitly set `"seed_control": "unavailable"` and omit both seeds. The CLI probes the output and records its hash before reusing the rubric. Keep generator receipts to verify settings.

For Figure 11, the generation grid was 1280 × 736 with 361 frames. The delivered clips are 1280 × 720. The initial seed is 28110142 and the regeneration seed is 28610142. The original text encoding lengths are recorded separately from the shared generation settings. The adapter must handle its backend's text encoding and output formatting.

## Full gallery

Open `docs/index.html` for English or `docs/zh.html` for Chinese. The language switch keeps the current clip and playback position. Both pages share the media and the paper results. The gallery loads the selected pair when you reach it. **Play all** plays eight comparisons once. **Loop moment** repeats the highlighted passage, and **Sound** cycles between the right clip, the left clip and silence. Use the dropdown in the two LTX 2.5 examples to compare Free-form with Vibrics-Refine.

Run `python -m examples.gallery` to verify the 18 clips, six frozen rubrics and browser data offline. To make a portable copy with embedded media and the compact source download, run `python -m tools.build_html --output Vibrics.html` from the repository root. Use `python -m tools.build_html --language zh` for a portable copy that opens in Chinese. Both files support language switching. After editing the shared layout or the translation catalog in `docs/assets/zh.js`, run `python -m tools.build_zh` to refresh the Chinese entry point. Keep portable copies outside the published site. For GitHub Pages, serve the contents of `docs/` with separate assets.

## HappyWan demo

In the full repository, the six HappyWan manifests are in `docs/data/`. For a new evaluation, choose `stage.json`, `flowers.json`, `space.json`, `ash.json`, `falls.json` or `happywan.json` (market). Use `--candidate direct` for the first five and `--candidate initial` for the market. The smaller CLI download contains the sprint clips. Run `python -m examples.market` offline to check the five market files and view the automated video judgments for the two HappyWan clips.

The first command below selects the interface used in the demo. The evaluation command incurs model charges and scores the two saved videos against the included rubric. The last command separately evaluates the initial clip, proposes a new plan, **purchases one new HappyWan video** and scores it with the same rubric. Omit `--generator-command` to stop at the plan.

```sh
export VIBRICS_DECISION_API=chat
python vibrics.py evaluate docs/data/happywan.json --out runs/market-eval
chmod +x tools/happywan.py
python vibrics.py refine docs/data/happywan.json --out runs/market-refine --candidate initial \
  --generator-command "$PWD/tools/happywan.py"
```

The [HappyWan API](https://www.alibabacloud.com/help/en/model-studio/happywan-video-generation-api-reference) adapter uses the Beijing endpoint for text-to-video. It records a pending task before submitting. Resume with the same directory after a polling interruption. If the submission itself is unconfirmed, check the provider task list before starting a new run. Keep run directories private.
