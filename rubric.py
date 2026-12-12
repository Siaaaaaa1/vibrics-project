from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from order_review.media import read, sha
from order_review.cli import text


ROLE_MODELS = {
    'proposal_a': 'qwen3.8-max',
    'proposal_b': 'deepseek-v4.1-flash',
    'review': 'deepseek-v4.1-flash',
    'localize': 'qwen3.8-flash',
    'text': 'qwen3.8-flash',
    'visual': 'deepseek-v4.1-flash',
    'audio': 'qwen3.8-omni-flash',
    'craft': 'qwen3.8-flash',
    'refine': 'qwen3.8-flash',
    'holistic': 'deepseek-v4.1-flash',
}
CRAFT = {
    'rendering_quality': ('text_rendering', 'material_and_boundary_quality'),
    'text_presentation': ('readability_and_occlusion', 'text_hierarchy_and_consistency'),
    'visual_composition': ('composition', 'color'),
    'physical_and_motion_quality': ('physical_plausibility', 'secondary_motion'),
    'cinematography': ('shot_duration_and_information_density', 'shot_scale_and_transitions'),
    'subject_consistency': ('identity_consistency', 'clothing_prop_and_logo_details'),
    'artifacts': ('residual_visual_artifacts',),
}
VIDEO_CHANNELS = {'visual', 'audio', 'audiovisual', 'programmatic'}
METRICS = {'duration_s', 'width', 'height', 'aspect_ratio', 'fps', 'has_audio'}

PROPOSE = """Propose atomic evaluation criteria from the original request and its reference media.
Find explicit requirements, directly implied requirements, and reference facts. Preserve time,
spatial, and causal relations inside a criterion whenever the relation is part of the requirement.
Separate requirements that can fail independently. Cite the exact request excerpt or reference ID.
Specify observable acceptance conditions and the evidence needed to decide each criterion.
Separate measurable delivery specifications from semantic requirements."""

FUSE = """Merge overlapping proposals and resolve disagreements using the original request and
reference media. Keep distinct requirements, including temporal relations and source facts.
Use proposal text as suggestions. Return the full consolidated criteria."""

REVIEW = """Review the consolidated criteria against the original request and references.
Find and recover omissions, verify source facts, merge duplicates, and make conditions observable.
Construction observations may clarify valid and invalid realizations. They cannot add requirements.
Write challenge questions for plausible mistaken passes. Assign each requirement to relevant prompt,
process, and video stages. Give each stage its own acceptance condition and evidence requirements.
Assign visual, audio, audiovisual, or programmatic evaluation to each video criterion."""

SCHEMA = """Return a JSON object with a criteria array. Each entry contains:
- requirement: one independently assessable requirement
- source: the excerpt or reference ID supporting that requirement
- stages: an object with any of prompt, process, and video
- challenges: a possibly empty array of questions
Each stage contains acceptance and evidence strings. Omit applicability unless the source explicitly
makes the criterion conditional. Each video stage must contain a channel string chosen from
"visual", "audio", "audiovisual" or "programmatic". Use "visual" for behavior seen in frames.
Use "programmatic" for delivery checks. Example video stage for a ten-second duration:
{"acceptance":"The clip lasts ten seconds.","evidence":"Stream metadata.","channel":"programmatic",
"test":{"metric":"duration_s","operator":"eq","value":10}}.
Use only valid JSON. Express ratios as decimal numbers, never arithmetic expressions.
For a programmatic video stage give test with metric, operator, and value. Allowed metrics are
duration_s, width, height, aspect_ratio (width / height), fps, and has_audio. Allowed operators
are eq, min, and max. Use a numeric value, or a Boolean with eq for has_audio."""


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    return sha256(encoded).hexdigest()


def source_identity(request, paths):
    return {'request': request, 'references': [sha(path) for path in paths]}


def require_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} must be nonempty text')
    return value


def validate_criteria(value):
    if not isinstance(value, dict):
        raise ValueError('Expected a rubric JSON object')
    rows = value.get('criteria')
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty criteria array')
    requirements = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('A rubric criterion must be an object')
        requirement = require_text(row.get('requirement'), 'requirement')
        require_text(row.get('source'), 'source')
        key = ' '.join(requirement.casefold().split())
        if key in requirements:
            raise ValueError(f'Duplicate requirement: {requirement}')
        requirements.add(key)
        stages = row.get('stages')
        if not isinstance(stages, dict) or not stages or set(stages) - {'prompt', 'process', 'video'}:
            raise ValueError('Each criterion needs at least one recognized stage')
        for stage, spec in stages.items():
            if not isinstance(spec, dict):
                raise ValueError('A stage criterion must be an object')
            if 'applicability' in spec:
                require_text(spec['applicability'], 'applicability')
            require_text(spec.get('acceptance'), 'acceptance')
            require_text(spec.get('evidence'), 'evidence')
            if stage != 'video':
                continue
            if spec.get('channel') not in VIDEO_CHANNELS:
                raise ValueError('Unrecognized video evidence channel')
            if spec['channel'] == 'programmatic':
                test = spec.get('test')
                if not isinstance(test, dict):
                    raise ValueError('Programmatic criteria require a test object')
                metric, operator, target = test.get('metric'), test.get('operator'), test.get('value')
                if metric not in METRICS or operator not in ('eq', 'min', 'max'):
                    raise ValueError('Unsupported programmatic test')
                if metric == 'has_audio':
                    if type(target) is not bool or operator != 'eq':
                        raise ValueError('has_audio requires a Boolean equality test')
                elif type(target) not in (int, float) or not 0 < target < float('inf'):
                    raise ValueError('Programmatic test value must be a positive number')
        challenges = row.get('challenges', [])
        if not isinstance(challenges, list):
            raise ValueError('challenges must be an array')
        for item in challenges:
            require_text(item, 'challenge')


def build_standard(task_id, request, references, reference_parts, model, construction=()):
    require_text(task_id, 'task_id')
    require_text(request, 'request')
    source = source_identity(request, references)
    materials = [text({'request': request, 'reference_count': len(references)}), *reference_parts]

    def propose(role, perspective):
        return model(role, PROPOSE + '\n' + perspective + '\n' + SCHEMA, materials, validate_criteria)

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(propose, 'proposal_a', 'Prioritize exact content, facts, and delivery specifications.')
        b = pool.submit(propose, 'proposal_b', 'Prioritize audiovisual, spatial, and temporal relationships.')
        proposals = [a.result(), b.result()]
    fused = model('review', FUSE + '\n' + SCHEMA,
                  [*materials, text([proposal['data'] for proposal in proposals])], validate_criteria)
    reviewed = model('review', REVIEW + '\n' + SCHEMA,
                     [*materials, text(fused['data']), text({'construction_observations': construction})],
                     validate_criteria)
    criteria = [dict(row, id=f'R{index:03d}') for index, row in enumerate(reviewed['data']['criteria'], 1)]
    return seal({
        'task_id': task_id,
        'source': source,
        'criteria': criteria,
        'craft_dimensions': {key: list(aspects) for key, aspects in CRAFT.items()},
        'construction_sha256': [item['sha256'] for item in construction],
        'model_receipts': [record['receipt'] for record in [*proposals, fused, reviewed]],
    })


def seal(standard):
    return dict(standard, rubric_sha256=fingerprint(standard))


def load_standard(path: Path):
    standard = read(path)
    body = {key: value for key, value in standard.items() if key != 'rubric_sha256'}
    if standard.get('rubric_sha256') != fingerprint(body):
        raise ValueError('Frozen rubric checksum does not match its contents')
    validate_criteria(standard)
    ids = [require_text(row.get('id'), 'criterion ID') for row in standard['criteria']]
    if len(ids) != len(set(ids)):
        raise ValueError('Frozen criterion IDs must be distinct')
    if standard['craft_dimensions'] != {key: list(aspects) for key, aspects in CRAFT.items()}:
        raise ValueError('Craft dimensions differ from the paper scoring protocol')
    return standard
