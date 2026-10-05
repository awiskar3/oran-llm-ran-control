#!/usr/bin/env python3
"""Level 2: can an LLM choose RAN control knobs that meet an operator intent?

Each task in data/level2/tasks.jsonl (v1) is a degraded ns-3/5G-LENA environment,
its current knob settings, the per-UE KPM report they produce, and one
single-constraint intent that the current settings fail and at least one
oracle configuration meets without harming the other slice, both by more
than the environment's measured noise band (see level2_generate.py).

The LLM sees the KPM report, the current knobs, the knob schema and the
intent, and answers with a JSON object holding only the knobs it changes.
The proposal is merged into the current knobs, validated, and re-simulated
in the same environment (same RngRun, UEs and traffic); the intent is then
checked on the new report.

Metrics per model:
  * success: intent met after re-simulation AND no harm, i.e. no guarded
    slice lost more than intents.NO_HARM_DROP of its delivered ratio vs. the
    no-op (Wilson 95% CI; exact McNemar against the base model declared in
    configs/models.yaml). The prompt states the no-harm rule.
  * met:     intent met, ignoring harm; harmed = met but not success.
  * robust:  success with the threshold tightened by the task's noise margin,
    i.e. not a pass that a 1-2 ms traffic-timing shift could undo.
  * valid:   the answer parses and passes sim.validate_knobs. An invalid
    answer is not applied, so the network keeps its current knobs (a failure
    with gain 0).
  * gain:    (LLM - no-op) / (oracle best - no-op) on the intent metric,
    floored at -1 so one catastrophic answer cannot dominate the mean.

Reference points (no LLM): no-op, a random oracle candidate (the expected
success/gain of picking one of the task's oracle configurations uniformly),
and the oracle best / minimal configurations.

v2 (data/level2/tasks_v2.jsonl, the default; same questions as v1, so v1
answers stay valid) adds difficulty weighting, see
reports/level2planning/v2_difficulty_weighting.md. Each task stores its
weight w = -log2((k + 1) / (n + 2)), where k of the n oracle configs succeed;
the evaluator never recomputes it. Per model:
  * weighted: sum of w * success / sum of w (95% percentile bootstrap CI);
  * skill:    (weighted - random) / (1 - random), random = the expected
    weighted score of a random oracle candidate;
  * fine-tuned vs. base: paired sign-flip permutation test on w * success,
    Holm-corrected over the model pairs, next to the unweighted McNemar test;
  * sensitivity: unweighted success, 1/2/3 tier weights, k from robust successes.

Evaluation runs in two phases: first the LLM answers every task (GPU busy),
then all valid proposals are simulated in parallel (CPU busy). Both phases
resume: answers are appended to results/level2/<model>.jsonl as they come,
and the scoring phase fills in any unscored rows.

    python src/level2_eval.py --show-prompt
    python src/level2_eval.py --models qwen2.5-7b,qwen2.5-7b-oransight
    python src/level2_eval.py --report

With --phase answer / --phase simulate the two phases run separately, e.g. to
simulate one model while a remote GPU answers for the next
(scripts/l2_run_eval.sh).
"""

import argparse
import json
import math
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import intents, kpm, sim  # noqa: E402
from oranllm.llm import LocalModel, load_registry  # noqa: E402
from oranllm.stats import bootstrap_ci, holm, mcnemar_p, signflip_p, weighted_score, wilson  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data", "level2", "tasks_v2.jsonl")
OUT_DIR = os.path.join(REPO, "results", "level2")
GAIN_FLOOR = -1.0
# Output budget: room for a short explanation before (or after) the JSON object.
MAX_TOKENS = 1024

PROMPT = """You are an O-RAN RAN control expert working as an xApp in the Near-RT RIC.
Below is a downlink E2SM-KPM measurement report collected from a 5G NR network
(28 GHz, beamforming). Each row is one UE. Slice "urllc" carries small low-latency
packets on carrier 1; slice "embb" carries large best-effort packets on carrier 2.

{report}

Current control settings:
{current}

Control knobs you can change:
{schema}
Constraints:
- bandwidthBand1 + bandwidthBand2 must not exceed {budget:g} MHz.
- Each carrier needs at least {min_prbs} PRBs, where PRBs = bandwidth / (12 * 15 kHz * 2^numerology).
  Narrow carriers therefore need a low numerology.

Operator intent: {intent}
Side constraint: {guard}

Choose new settings so that the network meets the intent.
Respond with only a JSON object containing the knobs you change and their new values,
for example {example}. Use MHz for bandwidths and a list with one value per cell
(Cell 1 first) for cellPowerOffsets. Knobs you leave out keep their current value."""

EXAMPLE = '{"totalTxPower": 40, "bandwidthBand1": 40}'


def _mhz(hz):
    return f"{hz / 1e6:g}"


def _int(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def knobs_for_llm(knobs, n_cells):
    """Knob values in the units the LLM sees (MHz, offsets as a per-cell list)."""
    out = {}
    for k, v in knobs.items():
        if k.startswith("bandwidthBand"):
            out[k] = _int(v / 1e6)
        elif k == "cellPowerOffsets":
            out[k] = [_int(x) for x in sim.parse_offsets(v, n_cells)]
        else:
            out[k] = _int(v)
    return out


def schema_text(n_cells):
    lines = []
    for k, s in sim.KNOBS.items():
        if k.startswith("bandwidthBand"):
            rng = "one of " + ", ".join(_mhz(c) for c in s["choices"]) + " MHz"
        elif k == "cellPowerOffsets":
            rng = f"list of {n_cells} numbers, each in [{s['min']:g}, {s['max']:g}] dB"
        elif "choices" in s:
            rng = "one of " + ", ".join(str(c) for c in s["choices"])
        else:
            rng = f"[{s['min']:g}, {s['max']:g}] {s.get('unit', '')}".rstrip()
        lines.append(f"- {k}: {s['desc']}; {rng}")
    return "\n".join(lines)


def build_prompt(task):
    n = task["env"]["gNbNum"]
    cur = knobs_for_llm(task["knobs"], n)
    return PROMPT.format(
        report=kpm.to_text(task["noop"]["report"]),
        current="\n".join(f"- {k}: {json.dumps(v)}" for k, v in cur.items()),
        schema=schema_text(n), budget=sim.MAX_TOTAL_BANDWIDTH / 1e6, min_prbs=sim.MIN_PRBS,
        intent=task["intent"]["text"], guard=intents.guard_text(task["intent"]), example=EXAMPLE)


# --- answer parsing ------------------------------------------------------------

# Parser v2 (2026-10-05), from the replies of the 12-model v1 run
# (reports/response_analysis.md):
#   * made-up keys (e.g. "constraints", "PRBs") are ignored and listed in
#     ignored_keys instead of invalidating the answer (decided with the user);
#   * a complete {...} object with a syntax error is repaired (trailing commas,
#     Python literals, single quotes) or, failing that, its top-level knob pairs
#     are salvaged; a cut-off object (braces never close) is still no answer;
#   * the object that holds a known knob wins over earlier objects without one.
# Values are never guessed: out-of-range or unreadable knob values stay invalid.
PARSER_VERSION = 2


def _objects(t):
    """Yield (text, complete) for every top-level {...} object (never one nested in another)."""
    end = 0
    for m in re.finditer(r"\{", t):
        if m.start() < end:
            continue  # inside the previous object
        depth, in_str, esc = 0, False, False
        for i in range(m.start(), len(t)):
            c = t[i]
            if in_str:
                esc, in_str = (not esc and c == "\\"), in_str and not (c == '"' and not esc)
                continue
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    yield t[m.start():end], True
                    break
        else:
            yield t[m.start():], False
            return  # everything after an unclosed '{' is inside it


def _repair(s):
    """Fix common JSON slips; returns None if nothing changed."""
    r = re.sub(r",\s*([}\]])", r"\1", s)                         # trailing commas
    r = re.sub(r"\bTrue\b", "true", re.sub(r"\bFalse\b", "false", re.sub(r"\bNone\b", "null", r)))
    if '"' not in r and "'" in r:                                  # Python-style single quotes
        r = r.replace("'", '"')
    return r if r != s else None


_VALUE = r'(-?\d+(?:\.\d+)?(?:\s*[a-zA-Z]+)?|"[^"\n]*"|\[[^\[\]{}]*\])'


def _salvage(s):
    """Top-level "knob": value pairs of a complete but unparseable object.

    A knob whose value is not a plain number, string or flat list (e.g. a nested
    list or an expression) is kept as its raw text, so that normalise() reports
    it as unreadable instead of the knob silently disappearing.
    """
    out = {}
    for k in sim.KNOBS:
        for m in re.finditer(r'["\']?\b' + k + r'\b["\']?\s*:\s*', s):
            if s[:m.start()].count("{") - s[:m.start()].count("}") != 1:
                continue  # inside a nested object
            v = re.match(_VALUE + r"\s*[,}\n]", s[m.end():])
            if v is None:
                out[k] = s[m.end():m.end() + 40]  # unreadable on purpose
            else:
                try:
                    out[k] = json.loads(v.group(1))
                except json.JSONDecodeError:
                    out[k] = v.group(1)
            break
    return out or None


def extract_answer(text):
    """The proposed change in a reply: (dict, how) or (None, why).

    how: 'json' | 'repaired' | 'salvaged'; why: 'no JSON object' | 'JSON object cut off'.
    """
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    found, cut = [], False
    for s, complete in _objects(t):
        if not complete:
            cut = True
            continue
        for how, cand in (("json", s), ("repaired", _repair(s))):
            if cand is None:
                continue
            try:
                obj = json.loads(cand)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                found.append((obj, how))
                break
        else:
            obj = _salvage(s)
            if obj:
                found.append((obj, "salvaged"))
    rank = {"json": 0, "repaired": 1, "salvaged": 2}
    with_knob = [f for f in found if any(k in sim.KNOBS for k in f[0])]
    if with_knob:
        return min(with_knob, key=lambda f: rank[f[1]])
    if found:
        return found[0]
    return None, "JSON object cut off" if cut else "no JSON object"


def extract_json(text):
    """The proposed change as a dict (None if the reply holds none)."""
    return extract_answer(text)[0]


def _num(v):
    if isinstance(v, bool):
        raise ValueError(v)
    if isinstance(v, str):
        v = re.sub(r"(?i)\s*(mhz|dbm|db|hz)$", "", v.strip())
    return float(v)


def normalise(change, task):
    """Merge a proposed change into the current knobs.

    Returns (knobs, problems, ignored). Bandwidths may be given in MHz or Hz;
    offsets as a list, a comma-separated string, or a {cell_id: dB} mapping.
    Keys that are not knobs are ignored (listed in `ignored`); an answer with
    keys but no knob among them is a problem.
    """
    n = task["env"]["gNbNum"]
    knobs, errs = dict(task["knobs"]), []
    ignored = [k for k in change if k not in sim.KNOBS]
    if change and len(ignored) == len(change):
        return knobs, ["no knob among the keys: " + ", ".join(map(str, ignored))], ignored
    for k, v in change.items():
        if k not in sim.KNOBS:
            continue
        try:
            if k.startswith("bandwidthBand"):
                v = _num(v)
                v = v * 1e6 if v <= 1000 else v
            elif k.startswith("numerologyBwp"):
                f = _num(v)
                if not f.is_integer():
                    raise ValueError(v)
                v = int(f)
            elif k == "totalTxPower":
                v = _num(v)
            elif k == "cellPowerOffsets":
                if isinstance(v, dict):
                    vals = [0.0] * n
                    for c, x in v.items():
                        idx = int(re.sub(r"\D", "", str(c))) - 1
                        if not 0 <= idx < n:
                            raise ValueError(f"cell {c}")
                        vals[idx] = _num(x)
                    v = vals
                elif isinstance(v, (int, float)):
                    raise ValueError("need one value per cell")
                vals = sim.parse_offsets(v, n)
                if len(vals) != n:
                    errs.append(f"{k}: {len(vals)} values for {n} cells")
                    continue
                v = sim.format_offsets(vals)
            elif k == "scheduler":
                v = str(v).strip()
                v = {c.upper(): c for c in sim.KNOBS[k]["choices"]}.get(v.upper(), v)
        except (TypeError, ValueError) as e:
            errs.append(f"{k}: cannot read {v!r} ({e})")
            continue
        knobs[k] = v
    if not errs:
        errs = sim.validate_knobs(knobs, n)
    return knobs, errs, ignored


def parse_answer(text, task):
    """Everything the scorer needs from a reply, as row fields."""
    change, how = extract_answer(text)
    if change is None:
        knobs, errs, ignored = None, [how], []
        how = None
    else:
        knobs, errs, ignored = normalise(change, task)
    return {"change": change, "parse": how, "ignored_keys": ignored,
            "copies_example": change == json.loads(EXAMPLE),
            "knobs": knobs if not errs else None, "valid": not errs, "problems": errs,
            "parser": PARSER_VERSION}


def n_changed(a, b):
    return sum(a[k] != b[k] for k in sim.KNOBS)


# --- evaluation ----------------------------------------------------------------

def load_tasks(path):
    if not os.path.exists(path):
        sys.exit(f"{path} missing - run src/level2_generate.py first")
    return [json.loads(line) for line in open(path)]


def answer(model_key, tasks, registry, threads, path):
    """Phase 1: query the LLM for every task not yet answered."""
    done = {json.loads(line)["id"] for line in open(path)} if os.path.exists(path) else set()
    todo = [t for t in tasks if t["id"] not in done]
    print(f"[{model_key}] {len(done)} answered, {len(todo)} to go", flush=True)
    if not todo:
        return
    with LocalModel(registry[model_key], ctx=8192, threads=threads) as m, open(path, "a") as f:
        for n, t in enumerate(todo, 1):
            r = m.chat(build_prompt(t), max_tokens=MAX_TOKENS)
            f.write(json.dumps({
                "id": t["id"], "raw": r["text"], **parse_answer(r["text"], t),
                "latency_s": r["latency_s"], "prompt_tokens": r["prompt_tokens"],
                "completion_tokens": r["completion_tokens"], "finish_reason": r.get("finish_reason"),
                "max_tokens": MAX_TOKENS, "error": r.get("error")}) + "\n")
            f.flush()
            if n % 10 == 0:
                print(f"[{model_key}] {n}/{len(todo)}", flush=True)


def score_row(row, task, report=None):
    """Fill in value / success / gain for one answer (report = re-simulation)."""
    it = task["intent"]
    v_noop, v_best = task["noop"]["value"], task["oracle"]["best_value"]
    if not row["valid"]:
        v = v_noop
    elif report is None or "error" in report:
        row["sim_error"] = (report or {}).get("error", "not simulated")
        v = math.inf if intents.FAMILIES[it["family"]]["better"] == "lower" else 0.0
    else:
        v = intents.value(it, report)
        row["summary"] = kpm.summary(report)
        row["harm"] = intents.harm(it, report, task["noop"]["report"])
    row["value"] = v
    row["met"] = bool(row["valid"] and intents.meets(it, v))
    # a crashed simulation is already a failure, so harm only needs checking on real reports
    row["success"] = row["met"] and not row.get("harm")
    margin = task.get("noise", {}).get("margin")
    row["robust"] = bool(row["success"] and report is not None and "error" not in report and margin is not None
                         and intents.robust_meets(it, report, margin))
    row["gain"] = max(GAIN_FLOOR, intents.gain(it, v, v_noop, v_best))
    row["n_changed"] = n_changed(row["knobs"], task["knobs"]) if row["valid"] else 0
    if "difficulty" in task:
        row["w"] = task["difficulty"]["w"]
        row["score"] = row["w"] * row["success"]
    return row


def simulate(path, tasks, workers):
    """Phase 2: re-simulate every valid, unscored proposal and rewrite the file."""
    by_id = {t["id"]: t for t in tasks}
    rows = [json.loads(line) for line in open(path)]
    todo = [r for r in rows if "success" not in r and r["id"] in by_id]
    if not todo:
        return
    runs = [r for r in todo if r["valid"]]
    print(f"[{os.path.basename(path)}] simulating {len(runs)} proposals "
          f"({len(todo) - len(runs)} invalid)", flush=True)
    reports = sim.run_many([{**by_id[r["id"]]["env"], **r["knobs"]} for r in runs], workers=workers)
    rep = {r["id"]: x for r, x in zip(runs, reports)}
    for r in todo:
        score_row(r, by_id[r["id"]], rep.get(r["id"]))
    with open(path + ".tmp", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    os.replace(path + ".tmp", path)


SCORE_KEYS = ("value", "met", "success", "robust", "gain", "n_changed", "summary", "harm", "sim_error")
ASRUN_KEYS = ("valid", "problems", "knobs", "change", "value", "met", "success", "robust", "gain")


def rescore(path, tasks):
    """Re-parse every stored reply with the current parser (no model calls).

    The first rescore keeps the original verdict under "asrun". Rows whose
    validity or knobs change lose their scores, so the next --phase simulate
    re-simulates exactly those (usually cache misses only for new knob sets).
    """
    by_id = {t["id"]: t for t in tasks}
    rows = [json.loads(line) for line in open(path)]
    n_new = 0
    for r in rows:
        if r["id"] not in by_id:
            continue
        r.setdefault("asrun", {**{k: r.get(k) for k in ASRUN_KEYS}, "parser": r.get("parser", 1)})
        old = (r["valid"], r["knobs"])
        r.update(parse_answer(r["raw"], by_id[r["id"]]))
        if (r["valid"], r["knobs"]) != old:
            n_new += 1
            for k in SCORE_KEYS:
                r.pop(k, None)
    with open(path + ".tmp", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    os.replace(path + ".tmp", path)
    print(f"[{os.path.basename(path)}] re-parsed {len(rows)} replies; {n_new} changed and need "
          f"--phase simulate", flush=True)


# --- report --------------------------------------------------------------------

def score(df):
    k, n = int(df.success.sum()), len(df)
    lo, hi = wilson(k, n)
    return {"n": n, "success": k / n if n else math.nan, "ci95": f"[{lo:.3f}, {hi:.3f}]",
            "met": df.met.mean(), "harmed": (df.met & ~df.success).mean(), "robust": df.robust.mean(),
            "valid": df.valid.mean(), "gain": df.gain.mean(),
            "knobs_changed": df.n_changed[df.valid].mean() if df.valid.any() else math.nan,
            # how answers were read (parser v2 diagnostics; NaN for rows written before v2)
            "ignored_keys": df.ignored_keys.map(bool).mean() if "ignored_keys" in df else math.nan,
            "salvaged": (df.parse == "salvaged").mean() if "parse" in df else math.nan,
            "copies_example": df.copies_example.mean() if "copies_example" in df else math.nan,
            "cut_off": (df.finish_reason == "length").mean() if "finish_reason" in df else math.nan}


def baselines(tasks):
    """Baseline rows, and each baseline's per-task (expected) success by task id."""
    rows, vecs, ids = [], {}, [t["id"] for t in tasks]
    noop = pd.DataFrame([{"success": False, "met": False, "robust": False, "valid": True,
                          "gain": 0.0, "n_changed": 0} for _ in tasks])
    rows.append({"model": "no-op (keep current knobs)", "family": "baseline", **score(noop)})
    vecs[rows[-1]["model"]] = pd.Series(0.0, index=ids)

    def cand_row(t, c):
        if c.get("error"):
            return {"success": False, "met": False, "robust": False, "valid": True,
                    "gain": GAIN_FLOOR, "n_changed": n_changed(c["knobs"], t["knobs"])}
        return {"success": c.get("success", c["meets"]), "met": c["meets"], "robust": c.get("robust", False),
                "valid": True, "n_changed": n_changed(c["knobs"], t["knobs"]),
                "gain": max(GAIN_FLOOR, intents.gain(t["intent"], c["value"], t["noop"]["value"],
                                                     t["oracle"]["best_value"]))}

    # expected scores of one uniformly random oracle candidate per task
    per_task = [pd.DataFrame([cand_row(t, c) for c in t["candidates"]]).astype(float).mean() for t in tasks]
    exp = pd.DataFrame(per_task).mean()
    vecs[RANDOM] = pd.Series([p.success for p in per_task], index=ids)
    n = len(tasks)
    lo, hi = wilson(round(exp.success * n), n)
    rows.append({"model": RANDOM, "family": "baseline", "n": n,
                 "success": exp.success, "ci95": f"~[{lo:.3f}, {hi:.3f}]", "met": exp.met,
                 "harmed": exp.met - exp.success, "robust": exp.robust, "valid": 1.0,
                 "gain": exp.gain, "knobs_changed": exp.n_changed})
    for name, kkey in (("oracle best (intent metric)", "best_knobs"), ("oracle minimal", "minimal_knobs")):
        df = pd.DataFrame([cand_row(t, next(c for c in t["candidates"] if c["knobs"] == t["oracle"][kkey]))
                           for t in tasks])
        rows.append({"model": name, "family": "baseline", **score(df)})
        vecs[name] = pd.Series(df.success.astype(float).values, index=ids)
    return rows, vecs


RANDOM = "random oracle candidate (expected)"


def breakdown(runs, tasks, col):
    get = {"intent": lambda t: t["intent"]["family"], "env": lambda t: t["env_type"],
           "tier": lambda t: t["difficulty"]["tier"]}[col]
    key = {t["id"]: get(t) for t in tasks}
    out = {}
    for tag, df in runs.items():
        g = df.assign(grp=df.index.map(key)).groupby("grp").success.mean()
        out[tag] = g
    out = pd.DataFrame(out).T
    return out[[c for c in ("easy", "medium", "hard") if c in out]] if col == "tier" else out


def W(tasks, field="w"):
    return {t["id"]: t["difficulty"][field] for t in tasks}


def add_weighted(table, vecs, runs, tasks):
    """Weighted score, CI and skill columns, and the sensitivity table."""
    ids = [t["id"] for t in tasks]
    succ = dict(vecs)
    succ.update({tag: df.success.astype(float).reindex(ids) for tag, df in runs.items()})
    variants = {"headline w": W(tasks), "unweighted": {i: 1.0 for i in ids},
                "tier 1/2/3": W(tasks, "w_tier"), "w from robust k": W(tasks, "w_robust")}

    def ws(s, w):
        s = s.dropna()
        return weighted_score(s.tolist(), [w[i] for i in s.index])

    w = variants["headline w"]
    rand = ws(succ[RANDOM], w)
    cols = {"weighted": [], "w_ci95": [], "skill": []}
    for name in table.model:
        s = succ.get(name)
        if s is None:
            for c in cols.values():
                c.append(math.nan if c is not cols["w_ci95"] else "")
            continue
        v = ws(s, w)
        cols["weighted"].append(v)
        if name == RANDOM:
            cols["w_ci95"].append("")
        else:
            s = s.dropna()
            lo, hi = bootstrap_ci(s.tolist(), [w[i] for i in s.index])
            cols["w_ci95"].append(f"[{lo:.3f}, {hi:.3f}]")
        cols["skill"].append((v - rand) / (1 - rand))
    pos = list(table.columns).index("ci95") + 1
    for j, (c, vals) in enumerate(cols.items()):
        table.insert(pos + j, c, vals)
    sens = pd.DataFrame([{"model": name, **{k: ws(s, wv) for k, wv in variants.items()}}
                         for name, s in succ.items()])
    return table, sens


def report(tasks, registry):
    ids = {t["id"] for t in tasks}
    rows, vecs = baselines(tasks)
    runs, asrun = {}, []
    for f in sorted(os.listdir(OUT_DIR)) if os.path.isdir(OUT_DIR) else []:
        if not f.endswith(".jsonl"):
            continue
        tag = f[:-6]
        df = pd.DataFrame([json.loads(line) for line in open(os.path.join(OUT_DIR, f))])
        if "success" not in df:
            print(f"{tag}: not scored yet - rerun with --phase simulate --models {tag}")
            continue
        df = df[df.id.isin(ids)].drop_duplicates("id")
        if "asrun" in df:  # as-run vs. current over every answer, scored or not
            a = pd.DataFrame(df.asrun.tolist(), index=df.index)
            asrun.append({"model": tag, "asrun_valid": a.valid.mean(), "valid": df.valid.mean(),
                          "asrun_success": a.success.fillna(False).astype(bool).mean(),
                          "asrun_gain": a.gain.mean(),
                          "changed_answers": sum(x != y or k != j for x, y, k, j in
                                                 zip(a.valid, df.valid, a.knobs, df.knobs))})
        missing = len(ids) - int(df.success.notna().sum())
        df = df[df.success.notna()].set_index("id")
        for c in ("success", "met", "robust", "valid"):
            df[c] = df[c].astype(bool)
        shown = tag
        if missing:  # never compare a partial run silently
            print(f"WARNING: {tag}: {missing} of {len(ids)} tasks unanswered or unscored "
                  f"(--phase simulate --models {tag}); left out of the paired tests")
            shown = f"{tag} (INCOMPLETE, {missing} missing)"
        else:
            runs[tag] = df
        rows.append({"model": shown, "family": registry.get(tag, {}).get("family", "?"),
                     **score(df), "sec_per_task": df.latency_s.mean()})
        if asrun and asrun[-1]["model"] == tag:
            asrun[-1].update(success=df.success.mean() if not missing else math.nan,
                             gain=df.gain.mean() if not missing else math.nan)
    table = pd.DataFrame(rows)
    weighted = all("difficulty" in t for t in tasks)
    if weighted:
        table, sens = add_weighted(table, vecs, runs, tasks)

    pairs = []
    for tag, df in runs.items():
        b = registry.get(tag, {}).get("base")
        if b in runs:
            common = df.index.intersection(runs[b].index)
            a_ok = runs[b].loc[common].success.tolist()
            f_ok = df.loc[common].success.tolist()
            p, n01, n10 = mcnemar_p(a_ok, f_ok)
            pairs.append({"fine_tuned": tag, "base": b, "n": len(common),
                          "base_success": sum(a_ok) / len(common), "ft_success": sum(f_ok) / len(common),
                          "base_gain": runs[b].loc[common].gain.mean(), "ft_gain": df.loc[common].gain.mean(),
                          "ft_only_success": n01, "base_only_success": n10, "mcnemar_p": p})
            if weighted:
                w = [W(tasks)[i] for i in common]
                pairs[-1].update({"base_weighted": weighted_score(a_ok, w), "ft_weighted": weighted_score(f_ok, w),
                                  "signflip_p": signflip_p(a_ok, f_ok, w)[0]})
    if pairs:
        for col in ("mcnemar_p", "signflip_p") if weighted else ("mcnemar_p",):
            for r, h in zip(pairs, holm([r[col] for r in pairs])):
                r[col + "_holm"] = h
    pairs = pd.DataFrame(pairs)

    envs = pd.Series([t["env_type"] for t in tasks]).value_counts().to_dict()
    fams = pd.Series([t["intent"]["family"] for t in tasks]).value_counts().to_dict()
    title = "v2: difficulty-weighted" if weighted else "v1"
    md = [f"# Level 2 — knob control results ({title}; single shot, single constraint)", "",
          f"{len(tasks)} tasks; environments {envs}; intents {fams}.",
          "success = intent met after re-simulation and no other slice lost more than "
          f"{round(100 * intents.NO_HARM_DROP)} points of delivered traffic; met = intent met, ignoring harm; "
          "harmed = met but not success; robust = success that also clears the threshold by the task's "
          "noise margin; valid = answer parses and passes the knob validator (invalid answers are not "
          f"applied); gain = normalised gain vs. the oracle best, floored at {GAIN_FLOOR:g}; "
          "knobs_changed = mean over valid answers. Parser diagnostics: ignored_keys = answers with "
          "made-up keys (ignored); salvaged = knob pairs read from an object with a JSON syntax error; "
          "copies_example = answer is the prompt's example verbatim; cut_off = reply stopped by the "
          "token budget (recorded from parser v2 on)." + (
              " weighted = sum of w * success / sum of w, with w = -log2((k + 1) / (n + 2)) when k of "
              "the task's n oracle configs succeed (95% percentile bootstrap CI over tasks); skill = "
              "(weighted - random) / (1 - random), where random is the random oracle candidate's "
              "expected weighted score." if weighted else ""), "",
          table.to_markdown(index=False, floatfmt=".3f"), ""]
    if not pairs.empty:
        md += ["## Fine-tuned vs. base (paired" + (
                   "; exact McNemar on success and sign-flip permutation test on w * success, "
                   "both Holm-corrected over the pairs)" if weighted else ", exact McNemar on success)"), "",
               pairs.to_markdown(index=False, floatfmt=".3f"), ""]
    if weighted:
        md += ["## Sensitivity of the weighted score", "",
               "Same answers, other weightings: none (unweighted success), tier weights "
               "(easy 1 / medium 2 / hard 3 for >= 20% / 5-20% / < 5% of oracle configs succeeding), "
               "and w with k counting only robust oracle successes.", "",
               sens.to_markdown(index=False, floatfmt=".3f"), ""]
    if asrun:
        md += [f"## As run vs. current parser (v{PARSER_VERSION})", "",
               "asrun = the scoring recorded when the model answered; changed_answers = answers whose "
               "validity or knobs differ.", "",
               pd.DataFrame(asrun)[["model", "asrun_valid", "valid", "asrun_success", "success",
                                    "asrun_gain", "gain", "changed_answers"]]
               .to_markdown(index=False, floatfmt=".3f"), ""]
    if runs:
        md += ["## Success by environment type", "",
               breakdown(runs, tasks, "env").to_markdown(floatfmt=".2f"), "",
               "## Success by intent family", "",
               breakdown(runs, tasks, "intent").to_markdown(floatfmt=".2f"), ""]
        if weighted:
            tiers = pd.Series([t["difficulty"]["tier"] for t in tasks]).value_counts().to_dict()
            md += [f"## Success by difficulty tier (descriptive; tasks per tier {tiers})", "",
                   breakdown(runs, tasks, "tier").to_markdown(floatfmt=".2f"), ""]
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "summary.md"), "w") as f:
        f.write("\n".join(md))
    table.to_csv(os.path.join(OUT_DIR, "summary.csv"), index=False)
    print("\n".join(md))


def main():
    global OUT_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("LLM_THREADS", "6")))
    ap.add_argument("--workers", type=int, default=None, help="parallel simulations")
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--phase", choices=("all", "answer", "simulate", "rescore"), default="all",
                    help="answer = LLM only, simulate = score existing answers only, "
                         "rescore = re-parse stored replies with the current parser (then simulate)")
    args = ap.parse_args()

    OUT_DIR = args.out_dir
    tasks = load_tasks(args.data)
    if args.show_prompt:
        print(build_prompt(tasks[0]))
        return
    registry = load_registry()
    if not args.report:
        os.makedirs(OUT_DIR, exist_ok=True)
        keys = [k for k in args.models.split(",") if k]
        if args.phase == "rescore" and not keys:   # default: every stored run
            keys = sorted(f[:-6] for f in os.listdir(OUT_DIR) if f.endswith(".jsonl"))
        paths = {k: os.path.join(OUT_DIR, f"{k}.jsonl") for k in keys}
        if args.phase == "rescore":
            for k in keys:
                rescore(paths[k], tasks)
            report(tasks, registry)
            return
        if args.phase != "simulate":
            for k in keys:            # all LLM work first (GPU) ...
                answer(k, tasks, registry, args.threads, paths[k])
        if args.phase != "answer":
            for k in keys:            # ... then all simulations (CPU)
                if os.path.exists(paths[k]):
                    simulate(paths[k], tasks, args.workers)
        if args.phase == "answer":
            return
    report(tasks, registry)


if __name__ == "__main__":
    main()
