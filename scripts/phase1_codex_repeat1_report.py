#!/usr/bin/env python3
"""Verify and summarize the reduced Codex comparison: repeat 1 only.

This report is read-only with respect to inference answer files. It writes only
new scoped audit/summary files beside the Codex full-suite results.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))

from phase1_evaluate import (  # noqa: E402
    MAX_TOKENS, MAX_TOKENS_DIRECT, parse_answer, parse_reply, prompt,
)
from oranllm.codex_cli import CONFIG, CodexModel, backend_metadata, bind_codex, validate_request  # noqa: E402
from oranllm.provenance import digest, file_hash  # noqa: E402
from oranllm.stats import wilson  # noqa: E402


MODELS = ('codex-gpt-6-astra-low', 'codex-gpt-6-luna-low')
LABELS = ('normal', 'congestion', 'coverage', 'interference', 'slice_imbalance')


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def l1_metrics(rows):
    n = len(rows)
    correct = sum(bool(row['correct']) for row in rows)
    f1 = {}
    for label in LABELS:
        tp = sum(row['pred'] == label and row['label'] == label for row in rows)
        fp = sum(row['pred'] == label and row['label'] != label for row in rows)
        fn = sum(row['pred'] != label and row['label'] == label for row in rows)
        f1[label] = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
    return {
        'correct': correct,
        'accuracy': correct / n if n else None,
        'macro_f1': sum(f1.values()) / len(LABELS) if n else None,
        'per_label_f1': f1,
        'predictions': dict(collections.Counter(row['pred'] for row in rows)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', default='results/phase1/codex_v1/full')
    ap.add_argument('--ns3-scored-dir', help='optional isolated scoring-copy directory from the pinned ns-3 run')
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    if not out.is_relative_to(ROOT / 'results/phase1/codex_v1'):
        raise ValueError('Expected the existing versioned Codex result directory')

    harness = json.loads((CONFIG / 'harness.json').read_text())
    specs = {model['key']: model for model in harness['models']}
    if set(MODELS) - set(specs):
        raise ValueError('Frozen Codex model roster is missing a target model')

    audit_runs = []
    summary_runs = []
    identity_common = None
    threads = set()
    traces = set()
    for level, expected_n, budget in ((1, 600, MAX_TOKENS_DIRECT), (2, 240, MAX_TOKENS)):
        data_path = ROOT / f'data/phase1/l{level}_v2.jsonl'
        tasks = read_jsonl(data_path)
        if len(tasks) != expected_n or len({task['id'] for task in tasks}) != expected_n:
            raise ValueError(f'Canonical L{level} dataset size/IDs changed')
        expected_ids = {task['id'] for task in tasks}
        task_by_id = {task['id']: task for task in tasks}
        prompts = [prompt(task, level, 0) for task in tasks]

        for model_key in MODELS:
            path = out / 'repeat1' / f'l{level}' / f'{model_key}.jsonl'
            meta_path = Path(str(path) + '.meta.json')
            if not path.is_file() or not meta_path.is_file():
                raise ValueError(f'Missing repeat-1 answer file or identity sidecar: {path}')
            spec = specs[model_key]
            identity_sha = bind_codex(path, tasks, prompts, spec, 2, budget)
            meta = json.loads(meta_path.read_text())
            identity = meta['identity']
            expected_ids_for_run = set(expected_ids)
            rows = read_jsonl(path)
            ids = [row.get('id') for row in rows]
            missing = sorted(expected_ids - set(ids))
            unexpected = sorted(set(ids) - expected_ids)
            duplicates = sorted(case_id for case_id, count in collections.Counter(ids).items() if count > 1)
            if missing or unexpected or duplicates or len(rows) != expected_n:
                raise ValueError(f'Incomplete/noncanonical run {path}: missing={missing}, unexpected={unexpected}, duplicate={duplicates}')
            if identity['dataset_sha256'] != digest(tasks):
                raise ValueError(f'Dataset identity mismatch: {path}')
            if identity['prompt_sha256'] != digest(prompts):
                raise ValueError(f'Prompt-set identity mismatch: {path}')
            if identity['model'] != spec or identity['parser'] != 2:
                raise ValueError(f'Model/parser identity mismatch: {path}')
            if identity['requested_max_tokens'] != budget or identity['enforced_max_tokens'] is not None or identity['seed'] is not None:
                raise ValueError(f'Unexpected generation controls: {path}')
            current_common = {
                'cli_sha256': identity['cli_sha256'],
                'harness': identity['harness'],
                'sources': identity['sources'],
                'cli_version': harness['cli_version'],
                'classification': harness['classification'],
            }
            if identity_common is None:
                identity_common = current_common
            elif identity_common != current_common:
                raise ValueError('Repeat-1 outputs do not share the same frozen evaluator/harness identity')

            for row in rows:
                case_id = row['id']
                task = task_by_id[case_id]
                expected_prompt = prompt(task, level, 0)
                if row.get('identity_sha256') != identity_sha or row.get('prompt_sha256') != digest(expected_prompt):
                    raise ValueError(f'Answer identity/prompt mismatch for {model_key} L{level} {case_id}')
                if (row.get('configured_model_id') != spec['model_id'] or
                    row.get('returned_model_id') != spec['model_id'] or
                    row.get('reasoning_effort') != spec['reasoning_effort'] or
                    row.get('cli_version') != harness['cli_version'] or
                    row.get('protocol') != harness['classification'] or
                    row.get('enforced_output_token_cap') is not None):
                    raise ValueError(f'Provider/model setting mismatch for {model_key} L{level} {case_id}')
                if level == 1:
                    pred, method = parse_reply(row['raw'])
                    if (row.get('pred') != pred or row.get('parse') != method or
                        row.get('label') != task['label'] or row.get('correct') != (pred == task['label'])):
                        raise ValueError(f'L1 parser/gold mismatch for {model_key} {case_id}')
                else:
                    parsed = parse_answer(row['raw'], task)
                    if any(row.get(key) != value for key, value in parsed.items()):
                        raise ValueError(f'L2 parser mismatch for {model_key} {case_id}')
                    if any(key in row for key in ('success', 'gain', 'sim_error')):
                        raise ValueError(f'L2 inference rows must remain unscored proposals: {case_id}')

                trace = ROOT / row['trace']
                if not trace.is_dir() or str(trace) in traces:
                    raise ValueError(f'Missing/reused trace directory for {case_id}')
                traces.add(str(trace))
                request = json.loads((trace / 'request.json').read_text())
                request_audit = validate_request(request, expected_prompt, spec['model_id'])
                saved_audit = json.loads((trace / 'request-audit.json').read_text())
                if request_audit != saved_audit or not saved_audit.get('tools_empty'):
                    raise ValueError(f'Request audit mismatch/tool access for {case_id}')
                if saved_audit.get('reasoning', {}).get('effort') != spec['reasoning_effort']:
                    raise ValueError(f'Reasoning effort mismatch for {case_id}')
                invocation = json.loads((trace / 'invocation.json').read_text())
                if invocation.get('empty_cwd_before') != [] or '--ephemeral' not in invocation.get('command', []):
                    raise ValueError(f'Fresh ephemeral process evidence missing for {case_id}')
                transport = json.loads((trace / 'transport.json').read_text())
                if transport != {'http_statuses': [200], 'errors': [], 'request_count': 1}:
                    raise ValueError(f'Unsuccessful/non-single transport for {case_id}')
                backend = backend_metadata(trace / 'backend-response.sse')
                if backend.get('backend_status') != 'completed' or backend.get('returned_model_id') != spec['model_id']:
                    raise ValueError(f'Backend completion/model mismatch for {case_id}')
                events = [json.loads(line) for line in (trace / 'cli-events.jsonl').read_text().splitlines()]
                thread = next(event['thread_id'] for event in events if event.get('type') == 'thread.started')
                if thread in threads:
                    raise ValueError(f'Reused CLI thread for {case_id}')
                threads.add(thread)
                output_text = '\n'.join(event['item']['text'] for event in events
                    if event.get('type') == 'item.completed' and event.get('item', {}).get('type') == 'agent_message')
                if output_text != row['raw']:
                    raise ValueError(f'Raw answer differs from CLI event trace for {case_id}')

            coverage = {
                'repeat': 'repeat1', 'level': f'l{level}', 'model_key': model_key,
                'model_id': spec['model_id'], 'expected': expected_n, 'completed': len(rows),
                'missing_ids': missing, 'unexpected_ids': unexpected, 'duplicate_ids': duplicates,
                'identity_sha256': identity_sha,
                'dataset_sha256': identity['dataset_sha256'],
                'prompt_set_sha256': identity['prompt_sha256'],
                'parser_version': identity['parser'],
                'requested_max_tokens': budget, 'enforced_max_tokens': None,
                'reasoning_effort': spec['reasoning_effort'],
                'cli_version': harness['cli_version'],
                'answer_sha256': file_hash(path),
            }
            audit_runs.append(coverage)
            detail = dict(coverage)
            if level == 1:
                detail['l1_metrics'] = l1_metrics(rows)
            else:
                detail['l2_proposals_valid'] = sum(bool(row['valid']) for row in rows)
                detail['l2_proposals_invalid'] = expected_n - detail['l2_proposals_valid']
                detail['l2_scoring'] = 'pending; proposal parsing/validity only, no ns-3 success claimed'
            summary_runs.append(detail)

    audit = {
        'scope': 'primary comparison: repeat 1 only; repeat2/repeat3 excluded',
        'complete': len(audit_runs) == 4 and all(run['completed'] == run['expected'] for run in audit_runs),
        'answers_verified': sum(run['completed'] for run in audit_runs),
        'answers_expected': 1680,
        'missing_answers': sum(len(run['missing_ids']) for run in audit_runs),
        'unique_fresh_threads': len(threads),
        'unique_trace_directories': len(traces),
        'identity_common': identity_common,
        'runs': audit_runs,
    }
    (out / 'repeat1_comparison_audit.json').write_text(json.dumps(audit, indent=2) + '\n')

    scoring = None
    if args.ns3_scored_dir:
        scored_dir = Path(args.ns3_scored_dir).resolve()
        provenance_path = scored_dir / 'ns3_scoring_provenance.json'
        if not provenance_path.is_file():
            raise ValueError('Pinned ns-3 provenance file is required before including L2 simulation scores')
        provenance = json.loads(provenance_path.read_text())
        scored_runs = {}
        for model_key in MODELS:
            scored_path = scored_dir / f'{model_key}.jsonl'
            if not scored_path.is_file():
                raise ValueError(f'Missing isolated ns-3 scoring output: {scored_path}')
            scored_rows = read_jsonl(scored_path)
            expected_ids = {row['id'] for row in read_jsonl(out / 'repeat1' / 'l2' / f'{model_key}.jsonl')}
            scored_ids = [row.get('id') for row in scored_rows]
            if len(scored_rows) != 240 or set(scored_ids) != expected_ids or len(set(scored_ids)) != 240:
                raise ValueError(f'Scoring copy has incomplete or foreign task IDs: {scored_path}')
            if any('success' not in row or 'gain' not in row for row in scored_rows):
                raise ValueError(f'Unscored row remains in pinned ns-3 result: {scored_path}')
            recorded = provenance['model_runs'][model_key]
            if file_hash(scored_path) != recorded['scored_sha256'] or recorded['rows'] != 240:
                raise ValueError(f'Scored result does not match pinned ns-3 provenance: {scored_path}')
            valid = [row for row in scored_rows if row['valid']]
            successes = sum(bool(row['success']) for row in scored_rows)
            ci_low, ci_high = wilson(successes, len(scored_rows))
            scored_runs[model_key] = {
                'rows': len(scored_rows),
                'valid_proposals': len(valid),
                'invalid_proposals': len(scored_rows) - len(valid),
                'successful_tasks': successes,
                'success_rate': successes / len(scored_rows),
                'success_wilson_95': [ci_low, ci_high],
                'intent_met': sum(bool(row['met']) for row in scored_rows),
                'robust_successes': sum(bool(row['robust']) for row in scored_rows),
                'mean_gain': sum(float(row['gain']) for row in scored_rows) / len(scored_rows),
                'sim_errors': sum(bool(row.get('sim_error')) for row in scored_rows),
                'scored_answer_sha256': file_hash(scored_path),
            }
        scoring = {
            'method': 'isolated scoring copy; pinned Phase 1 ns-3 binary; see ns3_scoring_provenance.json',
            'directory': str(scored_dir.relative_to(ROOT)),
            'provenance_file': str(provenance_path.relative_to(ROOT)),
            'binary_sha256': provenance['binary_sha256'],
            'source_sha256': provenance['source_sha256'],
            'runs': scored_runs,
        }
        for detail in summary_runs:
            if detail['level'] == 'l2':
                detail['l2_simulation_metrics'] = scored_runs[detail['model_key']]
                detail['l2_scoring'] = 'pinned ns-3 scoring complete; proposals remain distinct from simulation successes'

    summary = {
        'classification': 'Codex-harness supplemental',
        'scope': 'One complete repeat per model: GPT-6 Astra repeat1 and GPT-6 Luna repeat1',
        'reduced_from': 'three repeats per model in the original plan; reduced to one because of time/quota constraints',
        'replication_limitation': 'One repeat gives no between-repeat variability estimate and weaker replication than the other Phase 1 model evaluations.',
        'complete': audit['complete'],
        'answers_verified': audit['answers_verified'],
        'answers_expected': audit['answers_expected'],
        'missing_answers': audit['missing_answers'],
        'runs': summary_runs,
        'protocol_limitations': json.loads((CONFIG / 'harness.json').read_text())['limitations'],
        'l2_scoring': scoring or 'pending; the pinned ns-3 simulator was verified and scoring is in progress in an isolated directory',
        'historical_context': 'The original three-repeat plan and full-suite partial outputs are retained unchanged. Repeat2/repeat3 are excluded from this comparison.',
    }
    (out / 'repeat1_comparison_summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    lines = [
        '# GPT-6 Codex-harness supplemental comparison — repeat 1 only', '',
        'Scope is deliberately reduced from three repeats per model to one repeat per model because of time/quota constraints. Repeat2/repeat3 partial data remain preserved but are excluded.',
        '',
        f"Answer rows verified: {summary['answers_verified']}/{summary['answers_expected']}; missing: {summary['missing_answers']}.",
        'This single-repeat comparison has weaker replication than the other Phase 1 model evaluations and does not estimate between-repeat variability.',
        '',
        '| Model | L1 answers | L1 accuracy | L1 macro-F1 | L2 proposals | Parsed valid proposals | L2 simulation scoring |',
        '|---|---:|---:|---:|---:|---:|---|',
    ]
    for model in MODELS:
        l1 = next(run for run in summary_runs if run['level'] == 'l1' and run['model_key'] == model)
        l2 = next(run for run in summary_runs if run['level'] == 'l2' and run['model_key'] == model)
        metrics = l1['l1_metrics']
        score_text = 'Pending; proposals are not successes'
        if scoring:
            simm = l2['l2_simulation_metrics']
            lo, hi = simm['success_wilson_95']
            score_text = f"{simm['successful_tasks']}/{simm['rows']} ({simm['success_rate']:.3f}, 95% Wilson [{lo:.3f}, {hi:.3f}]); gain {simm['mean_gain']:.3f}"
        lines.append(f"| {l1['model_id']} | {l1['completed']}/{l1['expected']} | {metrics['accuracy']:.4f} | {metrics['macro_f1']:.4f} | {l2['completed']}/{l2['expected']} | {l2['l2_proposals_valid']}/{l2['expected']} | {score_text} |")
    lines += [
        '',
        'Codex CLI 0.160.1; exact configured IDs gpt-6-astra and gpt-6-luna; low reasoning effort. Temperature, seed, and enforced output-token caps are unsupported. Requested budgets are metadata only. Classification remains Codex-harness supplemental.',
        '',
        'L2 consists of configuration proposals. Simulation success/gain, when present, come only from the separate pinned ns-3 scoring copy and are not properties of the proposal file itself.',
        (f"Pinned ns-3 binary SHA-256: `{scoring['binary_sha256']}`; source SHA-256: `{scoring['source_sha256']}`. Provenance: `{scoring['provenance_file']}`." if scoring else 'Pinned simulator binary/source verification is recorded in the scoring provenance file when the pass completes.'),
        '',
        'Reproduce the focused audit/summary with `PYTHONPATH=src <python> scripts/phase1_codex_repeat1_report.py --ns3-scored-dir results/phase1/codex_v1/full/ns3_scored_repeat1`. The original `summary.md`/`summary.json` remain the historical full-suite partial summary.',
        '',
    ]
    (out / 'repeat1_comparison_summary.md').write_text('\n'.join(lines))
    print(json.dumps({key: audit[key] for key in ('complete', 'answers_verified', 'answers_expected', 'missing_answers', 'unique_fresh_threads')}, indent=2))


if __name__ == '__main__':
    main()
