#!/usr/bin/env python3
"""Verify the tracked offline-evaluation snapshots match the current evaluator.

This is reproducibility evidence for the authored fixture and policy corpus. It
does not measure provider quality, prove artifact authenticity, or execute a
repair.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

from repair_proof.evaluate import evaluate, write_csv

REPORTS=(
    (ROOT/'docs'/'evaluation-development.json',False),
    (ROOT/'docs'/'evaluation-all.json',True),
)
NULL_METRICS=(
    'semantic_evidence_accuracy','before_fail_after_pass','live_model_quality',
    'live_latency_ms','live_tokens','cost_usd',
)

def read_report(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>262144:
        raise ValueError(f'Unsafe evaluation report: {path.name}')

    def unique_fields(pairs):
        # A normal JSON decode silently keeps only the last value for each key.
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError(f'Duplicate field in evaluation report: {path.name}')
        return fields

    try:
        report=json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_fields)
    except (OSError,json.JSONDecodeError) as error:
        raise ValueError(f'Unreadable evaluation report: {path.name}') from error
    if not isinstance(report,dict):
        raise ValueError(f'Invalid evaluation report: {path.name}')
    return report

def check_invariants(report,path,include_holdouts):
    if report.get('mode')!='authored_replay_policy_only':
        raise ValueError(f'Unexpected evaluation mode: {path.name}')
    if report.get('include_holdouts') is not include_holdouts:
        raise ValueError(f'Unexpected holdout setting: {path.name}')
    rows=report.get('rows')
    if not isinstance(rows,list):
        raise ValueError(f'Invalid fixture rows: {path.name}')
    ids=set()
    for row in rows:
        fixture_id=row.get('id') if isinstance(row,dict) else None
        if not isinstance(fixture_id,str) or fixture_id in ids:
            raise ValueError(f'Invalid fixture rows: {path.name}')
        ids.add(fixture_id)
    for field in NULL_METRICS:
        if field not in report or report[field] is not None:
            raise ValueError(f'Unearned metric in evaluation report: {path.name}')

def verify():
    for path,include_holdouts in REPORTS:
        observed=read_report(path)
        check_invariants(observed,path,include_holdouts)
        expected=evaluate(include_holdouts=include_holdouts)
        # Compare JSON values without treating true/false as 1/0.
        if json.dumps(observed,sort_keys=True)!=json.dumps(expected,sort_keys=True):
            raise ValueError(f'Evaluation report differs from current evaluator: {path.name}')
    return len(REPORTS)

def verify_csv(path):
    """Compare parsed fields, allowing either complete scope in any row order."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 262144:
        raise ValueError("Expected a regular CSV file up to 256 KiB")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        rows = sorted(reader)
    # Compare whole rows, including repeated IDs. A dict could hide duplicates.
    for _, include_holdouts in REPORTS:
        expected = io.StringIO(newline="")
        write_csv(evaluate(include_holdouts), expected)
        expected.seek(0)
        reference = csv.reader(expected)
        if header == next(reference) and rows == sorted(reference):
            return len(rows)
    raise ValueError("CSV differs from both complete offline exports")


def main(argv=None):
    parser=argparse.ArgumentParser(
        description='Verify the tracked snapshots against the offline evaluator.',
    )
    parser.add_argument("--csv", type=Path, help="also check a saved CSV export")
    args = parser.parse_args(argv)
    try:
        count=verify()
        if args.csv is not None:
            print(f"Verified CSV with {verify_csv(args.csv)} cases.")
    except (OSError, ValueError, csv.Error) as error:
        print(f'Evaluation verification failed: {error}',file=sys.stderr)
        return 1
    print(f'Verified {count} evaluation reports.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
