"""Compute human alignment within requests and then average across experts and requests."""

import argparse
from collections import defaultdict
import csv
from itertools import combinations
import json
from math import isfinite, sqrt
from pathlib import Path
from statistics import correlation, mean


METRICS = ('kendall_tau_b', 'spearman_rho', 'pearson_r', 'ordering_accuracy')


def ranks(values):
    ordered = sorted(enumerate(values), key=lambda pair: pair[1])
    result = [0.0] * len(values)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and ordered[end][1] == ordered[start][1]:
            end += 1
        for index, _ in ordered[start:end]:
            result[index] = (start + end - 1) / 2
        start = end
    return result


def pearson(x, y):
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return correlation(x, y)


def per_request(pairs):
    x, y = zip(*pairs)
    concordant = discordant = ties_x = ties_y = expert_pairs = 0
    for (first_score, first_rating), (second_score, second_rating) in combinations(pairs, 2):
        dx = first_score - second_score
        dy = first_rating - second_rating
        ties_x += not dx
        ties_y += not dy
        expert_pairs += bool(dy)
        concordant += dx * dy > 0
        discordant += dx * dy < 0
    total = len(x) * (len(x) - 1) // 2
    denominator = sqrt((total - ties_x) * (total - ties_y))
    return dict(
        kendall_tau_b=(concordant-discordant)/denominator if denominator else None,
        spearman_rho=pearson(ranks(x), ranks(y)), pearson_r=pearson(x, y),
        ordering_accuracy=concordant/expert_pairs if expert_pairs else None,
    )


def averages(rows):
    return {name: mean(values) if (values := [row[name] for row in rows if row[name] is not None]) else None
            for name in METRICS}


def alignment(rows):
    groups = defaultdict(dict)
    for row in rows:
        group = groups[row['task_id'], row['expert']]
        identifier = row['candidate_id']
        if identifier in group:
            raise ValueError('Multiple scores for the same expert, request, and candidate')
        pair = float(row['prediction']), float(row['rating'])
        if not all(isfinite(score) for score in pair):
            raise ValueError('Alignment requires finite paired scores')
        group[identifier] = pair
    if not groups:
        raise ValueError('No paired expert and evaluator scores')
    experts = defaultdict(list)
    requests = defaultdict(list)
    for (task, expert), group in groups.items():
        score = per_request(list(group.values()))
        experts[expert].append(score)
        requests[task].append(score)
    expert_means = {name: averages(items) for name, items in sorted(experts.items())}
    return dict(
        average=averages([averages(scores) for scores in requests.values()]),
        experts=expert_means,
        mean_expert_accuracy=averages(list(expert_means.values()))['ordering_accuracy'],
        valid_requests={name: sum(row['ordering_accuracy'] is not None for row in items)
                        for name, items in sorted(experts.items())},
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paired_csv', type=Path)
    args = parser.parse_args()
    with args.paired_csv.open(newline='', encoding='utf-8-sig') as handle:
        print(json.dumps(alignment(csv.DictReader(handle)), indent=2, allow_nan=False))
