from concurrent.futures import ThreadPoolExecutor
from math import isclose, isfinite
from operator import ge, le
from pathlib import Path
from statistics import mean

from order_review.cli import text
from order_review.media import image_part, read, sha
from rubric import CRAFT, fingerprint, load_standard, require_text


LOCATE = """Locate evidence for the given frozen criterion on the candidate's timeline.
Use the overview and recorded observations. For a transition, include the before, during, and
after states. Return a JSON object with times (up to eight timestamps in seconds) and reason."""

JUDGE = """Judge exactly the supplied frozen stage criterion against its acceptance condition.
Use source materials for facts and the candidate evidence for what occurred. Challenge questions
guide inspection and cast no additional votes. A required element observed to be absent is
not_met. If the evidence cannot distinguish absence from incomplete coverage, use
insufficient_evidence. Return JSON with status (met, not_met, insufficient_evidence, or
not_applicable), evidence (an array of plain strings with timestamps or passages where applicable),
and reason. Use not_applicable only if a frozen applicability condition explicitly excludes the case."""

CRAFT_JUDGE = """Judge the supplied aspect of visual quality. Use 0–10 anchors: 0 = severe failure,
6 = broadly effective with local issues, 10 = consistently serves the content. For composition,
these anchors mean severe subject presentation failures, clear subjects with local layout issues,
and composition that consistently serves the content, respectively. Return JSON with
status (scored, not_applicable, or insufficient_evidence), score (a number on 0–10 for scored,
null otherwise), evidence (an array of plain strings with timestamps), and reason. Use not_applicable only when
the aspect has no genuine role in this video and request. Failure to render a requested element
does not establish inapplicability. Consider the evidence in the context of the request."""


def validate_judgment(value, *, craft=False, conditional=False):
    if not isinstance(value, dict):
        raise ValueError('Judgment must be an object')
    status = value.get('status')
    allowed = {'insufficient_evidence', 'not_applicable'} if craft or conditional else {'insufficient_evidence'}
    allowed.update({'scored'} if craft else {'met', 'not_met'})
    if status not in allowed:
        raise ValueError(f'Invalid judgment status: {status}')
    require_text(value.get('reason'), 'judgment reason')
    notes = value.get('evidence')
    if not isinstance(notes, list) or not all(isinstance(note, str) and note.strip() for note in notes):
        raise ValueError('Judgment evidence must be a list of nonempty strings')
    if status in {'met', 'not_met', 'scored'} and not notes:
        raise ValueError('A judgment must cite observations')
    if craft:
        score = value.get('score')
        if status == 'scored':
            if type(score) not in (int, float) or not 0 <= score <= 10:
                raise ValueError('Craft score must be between 0 and 10')
        elif score is not None:
            raise ValueError('Only scored Craft judgments carry scores')


def normalized(row):
    status = row['status']
    if status == 'not_applicable':
        return None
    if status == 'met':
        return 1.0
    if status == 'not_met':
        return 0.0
    if status == 'scored':
        return row['score'] / 10
    raise ValueError(f'Judgment has no point score: {status}')


def axis(rows):
    if any(row['status'] == 'insufficient_evidence' for row in rows):
        return None
    values = [value for row in rows if (value := normalized(row)) is not None]
    return mean(values) if values else None


def structured_scores(judgments):
    fulfillment = axis([item for item in judgments if item['stage'] == 'video' and item['axis'] == 'fulfillment'])
    craft_rows = [item for item in judgments if item['stage'] == 'video' and item['axis'] == 'craft']
    dimensions = {
        dimension: axis([row for row in craft_rows if row['dimension'] == dimension]) for dimension in CRAFT
    }
    available = [score for score in dimensions.values() if score is not None]
    craft = None if any(row['status'] == 'insufficient_evidence' for row in craft_rows) else (
        mean(available) if available else None
    )
    utility = 0.5 * (fulfillment + craft) if fulfillment is not None and craft is not None else None
    return dict(fulfillment=fulfillment, craft=craft, utility=utility, craft_dimensions=dimensions)


def programmatic(test, facts):
    measured = facts.get(test['metric'])
    requested = test['value']
    if measured is None:
        return dict(status='insufficient_evidence', evidence=[],
                    reason=f'Measurement unavailable for {test["metric"]}')
    match = {'min': ge, 'max': le, 'eq': lambda a, b: isclose(a, b, abs_tol=0.01)}
    passed = match[test['operator']](measured, requested)
    return dict(status='met' if passed else 'not_met',
                evidence=[f'{test["metric"]} measured {measured}; required {test["operator"]} {requested}'],
                reason='The delivery check passed.' if passed else 'The delivery check failed.')


def diagnose(judgments):
    parents = {}
    strengths = []
    for row in judgments:
        if row['axis'] == 'fulfillment':
            parents.setdefault(row['criterion_id'], {})[row['stage']] = row
        elif row['status'] == 'scored' and row['score'] >= 8:
            strengths.append(row)
    requirements = []
    for identifier, stages in parents.items():
        statuses = {stage: row['status'] for stage, row in stages.items()}
        if statuses.get('prompt') == 'not_met':
            action = 'restore_or_clarify_requirement'
        elif statuses.get('video') == 'not_met':
            action = 'revise_realization' if statuses.get('prompt') == 'met' else 'review_realization'
        elif statuses.get('video') == 'met':
            action = 'preserve_realized_requirement'
        else:
            action = 'gather_evidence' if 'insufficient_evidence' in statuses.values() else None
        requirements.append(dict(criterion_id=identifier, action=action, stages=stages))
    return dict(requirements=requirements, craft_strengths=strengths)


def timestamps(value, duration):
    times = value.get('times')
    if not isinstance(times, list) or len(times) > 8 or any(
        type(t) not in (float, int) or not isfinite(t) or not 0 <= t < duration for t in times
    ):
        raise ValueError('Evidence timestamps are outside the video')
    require_text(value.get('reason'), 'localization reason')


def evaluate(runtime, standard, candidate, video: Path, references, folder, workers):
    video_hash = sha(video)
    if video_hash in standard.get('construction_sha256', []):
        raise ValueError('A scored candidate was used during rubric construction')
    properties = runtime.properties(video)
    observation = runtime.video(video, folder)
    overview = image_part(runtime.out / folder / 'overview.jpg')
    duration = observation['duration_s']
    timeline = text(observation)
    source = text(standard['source']['request'])

    def judge(criterion, stage, spec):
        prompt = candidate.get('prompt')
        trace = candidate.get('process')
        is_video = stage == 'video'
        channel = spec.get('channel')
        conditional = bool(spec.get('applicability'))
        if channel == 'programmatic':
            verdict = programmatic(spec['test'], properties)
        elif (stage == 'prompt' and not prompt) or (stage == 'process' and not trace):
            verdict = dict(status='insufficient_evidence', evidence=[], reason=f'{stage} record is unavailable')
        else:
            target = text(dict(stage=stage, requirement=criterion['requirement'], source=criterion['source'],
                               criterion=spec, challenges=criterion.get('challenges', []) if is_video else []))
            common = [source, *references, target]
            validate = lambda value: validate_judgment(value, conditional=conditional)
            if is_video:
                material = [*common, timeline]
                if channel != 'audio':
                    material.append(overview)
                location = runtime.model('localize', LOCATE, material, lambda x: timestamps(x, duration))
                times = location['data']['times']
                frames = list(runtime.frames(video, times)) if channel != 'audio' else []
                role = 'audio' if channel in {'audio', 'audiovisual'} else 'visual'
                verdict = runtime.model(role, JUDGE, [*material, *frames], validate)
                if verdict['data']['status'] == 'insufficient_evidence' and times:
                    nearby = sorted({round(t + step, 3) for t in times for step in (-0.35, 0.35)
                                     if 0 <= t + step < duration})
                    extra = list(runtime.frames(video, nearby[:12])) if channel != 'audio' else []
                    if channel in {'audio', 'audiovisual'}:
                        extra.append(text(runtime.audio_windows(video, times, duration)))
                    verdict = runtime.model(role, JUDGE, [*material, *frames, *extra], validate)
                verdict = dict(verdict['data'], receipt=verdict['receipt'],
                               evidence_times_s=times, localization_receipt=location['receipt'])
            else:
                evidence = prompt if stage == 'prompt' else trace
                result = runtime.model('text', JUDGE, [*common, text(evidence)], validate)
                verdict = dict(result['data'], receipt=result['receipt'])
        return dict(verdict, stage=stage, axis='fulfillment', criterion_id=criterion['id'])

    def craft(dimension, aspect):
        target = text({'dimension': dimension, 'aspect': aspect})
        parts = [source, target, timeline, overview]
        validate = lambda x: validate_judgment(x, craft=True)
        result = runtime.model('craft', CRAFT_JUDGE, parts, validate)
        if result['data']['status'] == 'insufficient_evidence':
            location = runtime.model('localize', LOCATE, parts, lambda x: timestamps(x, duration))
            times = location['data']['times']
            if times:
                result = runtime.model('craft', CRAFT_JUDGE, [*parts, *runtime.frames(video, times)], validate)
        return dict(result['data'], receipt=result['receipt'], stage='video', axis='craft',
                    dimension=dimension, aspect=aspect)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(judge, row, stage, spec)
                for row in standard['criteria'] for stage, spec in row['stages'].items()]
        jobs.extend(pool.submit(craft, dimension, aspect) for dimension, aspects in CRAFT.items() for aspect in aspects)
        judgments = [job.result() for job in jobs]

    scores = structured_scores(judgments)
    report = dict(
        task_id=standard['task_id'], candidate_id=candidate['id'], rubric_sha256=standard['rubric_sha256'],
        video_sha256=video_hash, candidate_inputs=fingerprint(evaluation_inputs(candidate)), properties=properties,
        judgments=judgments, scores=scores, diagnostics=diagnose(judgments),
    )
    return dict(report, report_sha256=fingerprint(report))


def evaluation_inputs(candidate):
    return {key: value for key, value in candidate.items() if key != 'report'}


def load_report(path, standard_path, *, candidate_id, video, candidate=None):
    standard = load_standard(standard_path)
    report = read(path)
    expected = (standard['task_id'], standard['rubric_sha256'], candidate_id, sha(video))
    actual = (report.get('task_id'), report.get('rubric_sha256'), report.get('candidate_id'), report.get('video_sha256'))
    body = {key: value for key, value in report.items() if key != 'report_sha256'}
    if actual != expected or report.get('report_sha256') != fingerprint(body):
        raise ValueError('Report does not match the frozen rubric and candidate')
    if candidate is not None and report.get('candidate_inputs') != fingerprint(evaluation_inputs(candidate)):
        raise ValueError('Candidate evaluation inputs changed')
    return report
