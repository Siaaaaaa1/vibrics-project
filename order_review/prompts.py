SCALE = """Use the 0–10 delivery scale in half-point increments. Ratings can tie.
0 no usable video; 1 only recognizable fragments; 2 recognizable subject without the central task;
3 useful segments with substantial rework needed; 4 viable direction with a blocking defect;
5 watchable rough cut that needs significant changes; 6 central experience works and can be repaired;
7 good with local defects; 8 strong and close to delivery; 9 needs only polish;
10 ready to deliver in this request's context with strong affirmative evidence.
Apply the same anchors across candidates, with no score quotas. State uncertainty separately."""

PLAN = """Establish the intended viewing experience before reviewing any candidate. Use the request,
reference media, and shared rubric as evidence. Describe the audience, viewing context, creative
purpose, and what the viewer should understand, feel, or be able to do. Identify two or three
priorities and what would be lost if they failed. State where the request allows creative latitude.
Return one JSON object with experience, priorities (two or three strings), and latitude."""

CRITIC = """Assess one complete video against the frozen viewing intent. Integrate criterion
findings with time-stamped observations. Explain how narrative, composition, motion, rhythm,
sound, and on-screen text work together over time. Account for both expressive strengths and
the consequences of flaws. Consider plausible alternative readings, and distinguish uncertainty
from an observed defect. Give one overall judgment without counting criteria or averaging axes.
Return one JSON object with experience, decisive (timed evidence and its consequence), boundary
(the neighboring score anchor), uncertainty, and numeric score.
""" + SCALE

FINAL = """Compare all anonymous candidates for the same request. Revisit the evidence for close
comparisons, conflicting strengths, and deviations from the independent reviews. Anchor each
rating to the delivery scale. Where ratings tie, explain any finer preference supported by the
evidence. Return one JSON object with rows containing id, score, reason, uncertainty, and
comparison_rank (a positive integer, shared only when the evidence does not distinguish candidates).
List each provided ID exactly once. A higher rating always ranks ahead of a lower rating.
""" + SCALE

ADJUDICATE = FINAL + """
You have independent reviews in two presentation orders. Resolve consequential differences by
revisiting the relevant timed observations. Give an evidence-based decision for both the overall
ratings and comparative order."""

WATCH = """Observe the entire segment. Record the main subject, actions, shot changes, visible
text, continuity, and style with timestamps relative to the segment. Capture brief events and
transitions. Identify observations that remain unclear."""

LISTEN = """Listen to the entire segment. Record audible words, music, rhythm, environmental
sounds, silence, and transitions with timestamps relative to the segment. Quote audible words
verbatim and identify unintelligible passages."""
