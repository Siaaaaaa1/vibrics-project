"""Exercise the real scoring and diagnosis functions using synthetic judgments only."""
import argparse
from pathlib import Path

from evaluation import diagnose, structured_scores, validate_judgment
from order_review.media import save
from refinement import compare, compile_prompt, validate_plan
from rubric import CRAFT, load_standard, seal, source_identity


def demo(out: Path):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose an empty output directory for the synthetic demonstration.')
    request = 'Show a dark display that lights up.'
    criteria = [dict(id='R001', requirement='The display lights up.', source=request,
                     stages=dict(prompt=dict(acceptance='The prompt describes the transition.', evidence='Prompt text'),
                                 video=dict(channel='visual', acceptance='Visible dark-to-lit transition.',
                                            evidence='Before and after frames in temporal order.')),
                     challenges=['Is the display already illuminated at the start?'])]
    standard = seal(dict(task_id='synthetic-display', source=source_identity(request, []), criteria=criteria,
                         craft_dimensions={k: list(v) for k, v in CRAFT.items()}, construction_sha256=[]))
    save(out / 'standard.json', standard)
    standard = load_standard(out / 'standard.json')

    def report(candidate, status):
        # These are hand-authored illustrative observations, NOT Judge Agent responses.
        rows = [dict(criterion_id='R001', axis='fulfillment', stage='prompt', status='met',
                     evidence=['Synthetic prompt retains the transition.'], reason='Instruction retained.'),
                dict(criterion_id='R001', axis='fulfillment', stage='video', status=status,
                     evidence=['Synthetic observation: ' + ('dark then lit' if status == 'met' else 'already illuminated')],
                     reason='Illustrative video-stage decision.')]
        for dim, aspects in CRAFT.items():
            for aspect in aspects:
                applicable = dim == 'visual_composition'
                rows.append(dict(axis='craft', stage='video', dimension=dim, aspect=aspect,
                                 status='scored' if applicable else 'not_applicable', score=8 if applicable else None,
                                 reason='Synthetic score or applicability; no model was called.',
                                 evidence=['Hand-authored illustration.'] if applicable else []))
        for row in rows:
            validate_judgment(row, craft=row['axis'] == 'craft')
        return dict(synthetic=True, candidate_id=candidate, rubric_sha256=standard['rubric_sha256'],
                    judgments=rows, scores=structured_scores(rows), diagnostics=diagnose(rows))

    before, after = report('initial', 'not_met'), report('refined', 'met')
    plan = dict(rationale='Restore the requested temporal transition.', setup='A display in a dark scene.',
                events=[dict(start_s=0, end_s=1, action='Display stays dark.', shot='Fixed view.', audio='Silence.'),
                        dict(start_s=1, end_s=2, action='Display lights up and stays lit.', shot='Same view.', audio='Silence.')])
    validate_plan(plan, 2)
    for name, value in [('initial.json', before), ('refined.json', after),
                        ('production_plan.json', dict(synthetic=True, plan=plan, prompt=compile_prompt(plan))),
                        ('comparison.json', dict(synthetic=True, **compare(before, after)))]:
        save(out / name, value)
    print('Synthetic demonstration only; no media or API calls.')
    for label, row in [('Initial', before), ('Refined', after)]:
        print(label, ', '.join(f'{axis}={row["scores"][axis]*100:.1f}' for axis in ('fulfillment', 'craft', 'utility')))
    print(out / 'comparison.json')
    return before, after


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    demo(parser.parse_args().out)
