"""Summarize complete five-way expert rankings using the Table 4 protocol."""

import argparse
from collections import defaultdict
import csv
import json
from math import isfinite
from pathlib import Path
from statistics import mean

METHODS = ('Resample', 'Free-form', 'VQQA', 'VISTA', 'Vibrics-Refine')


def summarize(rows):
    ballots = defaultdict(dict)
    experts = set()
    for row in rows:
        group, expert, method = (row[key].strip() for key in ('set_id', 'expert', 'method'))
        if not group or not expert or method not in METHODS:
            raise ValueError('Each row requires a set, an expert and one of the five regeneration methods')
        ballot = ballots[group, expert]
        rank = float(row['rank'])
        if method in ballot or not isfinite(rank) or not 1 <= rank <= 5:
            raise ValueError('Duplicate method or invalid rank')
        ballot[method] = rank
        experts.add(expert)

    groups = {group for group, _ in ballots}
    if len(experts) != 2 or len(ballots) != 2 * len(groups):
        raise ValueError('Each set requires both experts')
    ranks = defaultdict(list)
    first = defaultdict(list)
    for ballot in ballots.values():
        if set(ballot) != set(METHODS):
            raise ValueError('An expert ranking must contain all five regenerated videos')
        for method, rank in ballot.items():
            ahead = sum(r < rank for r in ballot.values())
            tied = sum(r == rank for r in ballot.values())
            ranks[method].append(ahead + (tied + 1) / 2)
            first[method].append(0 if ahead else 1 / tied)
    return dict(sets=len(groups), experts=len(experts), methods={
        key: dict(mean_rank=mean(ranks[key]), top1_pct=100 * mean(first[key])) for key in METHODS
    })


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rankings', type=Path)
    args = parser.parse_args()
    with args.rankings.open(newline='', encoding='utf-8-sig') as stream:
        print(json.dumps(summarize(csv.DictReader(stream)), indent=2))
