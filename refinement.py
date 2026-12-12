from math import isfinite

from order_review.cli import text
from order_review.media import image_part
from rubric import require_text


REFINE = """Refine the previous video generation attempt. Use the original request and reference
materials as the authority for explicit requirements and facts. Use the initial prompt, available
process records, video observations, and criterion-level diagnosis to decide what to fix and
what to preserve. Preserve exact requested wording in its original language. Coordinate related
requirements within the available duration and generator constraints. Pay attention to the intended
viewing experience, continuity, shot scale, timing, and sound.
Return a JSON object with rationale, setup (global scene, subjects, and visual style), and events.
Each event has numeric start_s and end_s in seconds and nonempty action, shot, and audio strings.
Events are chronological, fit within duration_s and do not overlap. Keep a requested continuous shot
continuous across event boundaries. Write the plan in the language of the original request.
Use concrete generator-facing language for setup and event directions."""

INSPECT = """Use the diagnostic report, original request, and video overview to identify
moments that need closer inspection before revising the production plan. Identify up to eight
timestamps in the video. Return a JSON object with two fields. The times field must be an
array of numbers in seconds, each below the video duration. Do not use strings, units or objects
inside that array. The reason field is a single string explaining all selected timestamps.
Example: {"times":[0.0,1.5],"reason":"Inspect the opening and the first transition."}"""


def setup_text(setup):
    """Keep all scene directions when a model groups them under named fields."""
    if isinstance(setup, dict) and setup:
        lines = []
        for label, value in setup.items():
            parts = value if isinstance(value, list) else [value]
            direction = ' '.join(require_text(part, 'setup') for part in parts)
            lines.append(label.replace('_', ' ').capitalize() + '. ' + require_text(direction, 'setup'))
        return '\n'.join(lines)
    return require_text(setup, 'setup')


def validate_plan(plan, duration):
    require_text(plan.get('rationale'), 'rationale')
    setup_text(plan.get('setup'))
    events = plan.get('events')
    if not isinstance(events, list) or not events:
        raise ValueError('A production plan requires temporal events')
    previous = 0.0
    for event in events:
        start, end = event.get('start_s'), event.get('end_s')
        if any(type(t) not in (int, float) or not isfinite(t) for t in (start, end)):
            raise ValueError('Production event times must be finite numbers')
        if not previous <= start < end <= duration:
            raise ValueError('Production events must be chronological and fit the generator duration')
        for field in ('action', 'shot', 'audio'):
            require_text(event.get(field), field)
        previous = end


def compile_prompt(plan):
    lines = [setup_text(plan['setup'])]
    for event in plan['events']:
        lines.append(f'{event["start_s"]:g}–{event["end_s"]:g} s. {event["action"]} '
                     f'Shot. {event["shot"]} Audio. {event["audio"]}')
    return '\n'.join(lines)


def propose(runtime, standard, candidate, video, references, report, generator, folder):
    from evaluation import timestamps

    observation = runtime.video(video, folder)
    duration = generator['settings'].get('duration_s', observation['duration_s'])
    if type(duration) not in (int, float) or not isfinite(duration) or duration <= 0:
        raise ValueError('Generation duration must be positive')
    overview = image_part(runtime.out / folder / 'overview.jpg')
    parts = [text(dict(
        request=standard['source']['request'], criteria=standard['criteria'],
        initial_prompt=candidate['prompt'], process=candidate.get('process'),
        diagnosis=report['diagnostics'], video_observations=observation, generator=generator,
        duration_s=duration,
    )), *references, overview]
    location = runtime.model('localize', INSPECT, parts, lambda x: timestamps(x, observation['duration_s']))
    times = location['data']['times']
    inspected = [*runtime.frames(video, times), text(runtime.audio_windows(video, times, observation['duration_s']))]
    result = runtime.model('refine', REFINE, [*parts, *inspected], lambda x: validate_plan(x, duration))
    return dict(plan=result['data'], prompt=compile_prompt(result['data']),
                evidence_times_s=times, localization_receipt=location['receipt'], receipt=result['receipt'])


def compare(before, after):
    stages = lambda report: {row['criterion_id']: row['status'] for row in report['judgments']
                             if row['axis'] == 'fulfillment' and row['stage'] == 'video'}
    initial, revised = stages(before), stages(after)
    if before['rubric_sha256'] != after['rubric_sha256'] or set(initial) != set(revised):
        raise ValueError('Refinement comparison requires identical frozen criteria')
    changes = {}
    for criterion, status in initial.items():
        changes[criterion] = dict(initial=status, refined=revised[criterion])
    score_changes = {}
    for axis in ('fulfillment', 'craft', 'utility'):
        first, final = before['scores'][axis], after['scores'][axis]
        score_changes[axis] = final - first if first is not None and final is not None else None
    return dict(rubric_sha256=before['rubric_sha256'], judgments=changes, score_changes=score_changes)
