#!/usr/bin/env python3
"""Merge bench_v2 (01-05 for bonsai/mellum + archived ternary) with bench_v3 into unified eval.json."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from aggregate_eval import ALL_SANDBOXES, TECHNICAL_SANDBOXES, compute_penalty

RESULTS_DIR = Path("results")
EVAL_V2_PATH = RESULTS_DIR / "eval_v2.json"
RAW_EVAL_V3_PATH = RESULTS_DIR / "blind_eval_v3_raw.json"
KEY_V3_PATH = RESULTS_DIR / "blind_bench_v3" / "key.json"
SUMMARY_V3_CSV = RESULTS_DIR / "bench_v3_summary.csv"
OUT_CSV = RESULTS_DIR / "bench_v3_combined_summary.csv"
OUT_EVAL = RESULTS_DIR / "eval.json"

DAILY_SANDBOXES = [
    "06_daily_study_plan",
    "07_daily_readme",
    "08_daily_email_lecturer",
]
RERUN_MODELS = {"bonsai-27b-mlx", "mellum2.1-12b-a2.5b-thinking"}
ARCHIVED_MODELS = {"ternary-bonsai-2-27b-mlx"}

CSV_FIELDS = [
    "model", "sandbox", "variant", "source_run", "status", "diagnostic",
    "context_length", "max_context_length", "ttft_s", "total_s",
    "tok_s", "prompt_tokens_est", "think_tokens", "answer_tokens",
    "think_ratio", "raw_score", "effective_score", "error",
]


def main() -> int:
    eval_v2 = json.loads(EVAL_V2_PATH.read_text(encoding="utf-8"))
    raw_eval_v3 = json.loads(RAW_EVAL_V3_PATH.read_text(encoding="utf-8"))
    key_v3 = json.loads(KEY_V3_PATH.read_text(encoding="utf-8"))

    csv_v3: dict[tuple[str, str, str], dict] = {}
    with SUMMARY_V3_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            csv_v3[(row["model"], row["sandbox"], row["variant"])] = row

    v2_daily_lookup: dict[tuple[str, str], dict] = {}
    records: list[dict] = []

    # 1. Pull technical (01-05) for rerun models + all (01-08) for archived ternary from v2
    for r in eval_v2["records"]:
        m = r["model"]
        sb = r["sandbox"]
        if m in RERUN_MODELS and sb in DAILY_SANDBOXES:
            v2_daily_lookup[(m, sb)] = r
            continue
        if m in RERUN_MODELS or m in ARCHIVED_MODELS:
            rec = dict(r)
            rec["source_run"] = "bench_v2"
            rec["archived_from_v2"] = m in ARCHIVED_MODELS
            records.append(rec)

    # 2. Pull all 45 fresh records from v3
    v3_daily_lookup: dict[tuple[str, str], dict] = {}
    for task_key, labels in sorted(key_v3.items()):
        sandbox, variant = task_key.split("__", 1)
        judge_group = raw_eval_v3.get(task_key, {})
        for label, meta in sorted(labels.items()):
            model = meta["model"]
            row = csv_v3.get((model, sandbox, variant), meta)
            j = judge_group.get(label)
            if j is None:
                raise KeyError(f"Missing blind v3 evaluation for {task_key} / {label} ({model})")

            crit = list(j.get("critical_flags") or [])
            crit_sum = sum(int(c["score"]) for c in j.get("criteria", []))
            raw_score = float(crit_sum)
            eff_score, reasons = compute_penalty(row, raw_score, crit)

            rec = {
                "model": model,
                "sandbox": sandbox,
                "variant": variant,
                "task_key": task_key,
                "blind_label": label,
                "source_run": "bench_v3",
                "archived_from_v2": False,
                "status": row["status"],
                "diagnostic": row["diagnostic"],
                "context_length": int(row["context_length"]),
                "max_context_length": int(row["max_context_length"]),
                "ttft_s": float(row["ttft_s"]),
                "total_s": float(row["total_s"]),
                "tok_s": float(row["tok_s"]),
                "prompt_tokens_est": int(row["prompt_tokens_est"]),
                "think_tokens": int(row["think_tokens"]),
                "answer_tokens": int(row["answer_tokens"]),
                "think_ratio": float(row["think_ratio"]),
                "error": row.get("error", ""),
                "raw_score": raw_score,
                "effective_score": eff_score,
                "penalty_reasons": reasons,
                "critical_flags": crit,
                "criteria": j.get("criteria", []),
                "verdict": j.get("verdict", ""),
            }
            records.append(rec)
            if model in RERUN_MODELS and sandbox in DAILY_SANDBOXES:
                v3_daily_lookup[(model, sandbox)] = rec

    records.sort(key=lambda r: (r["model"], r["sandbox"], r["variant"]))
    assert len(records) == 78, f"Expected 78 unified records (6 models x 13 tasks), got {len(records)}"

    # Write combined CSV
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow(r)

    models = sorted({r["model"] for r in records})
    by_model: dict[str, list[dict]] = defaultdict(list)
    by_sandbox: dict[str, list[dict]] = defaultdict(list)
    by_key: dict[tuple[str, str, str], dict] = {}
    for r in records:
        by_model[r["model"]].append(r)
        by_sandbox[r["sandbox"]].append(r)
        by_key[(r["model"], r["sandbox"], r["variant"])] = r

    # Model summary
    model_summary = {}
    for m in models:
        rs = by_model[m]
        ok_runs = [r for r in rs if r["diagnostic"] == "ok"]
        ans_runs = [r for r in rs if r["answer_tokens"] > 0]
        model_summary[m] = {
            "archived_from_v2": m in ARCHIVED_MODELS,
            "total_tasks": len(rs),
            "ok_count": len(ok_runs),
            "answer_count": len(ans_runs),
            "stop_count": sum(1 for r in rs if r["status"] == "stop"),
            "timeout_count": sum(1 for r in rs if r["status"] == "timeout"),
            "length_count": sum(1 for r in rs if r["status"] == "length"),
            "empty_count": sum(1 for r in rs if r["diagnostic"] == "empty_answer"),
            "avg_raw_score": round(sum(r["raw_score"] for r in rs) / len(rs), 2),
            "avg_effective_score": round(sum(r["effective_score"] for r in rs) / len(rs), 2),
            "avg_raw_when_answered": round(sum(r["raw_score"] for r in ans_runs) / len(ans_runs), 2) if ans_runs else 0.0,
            "avg_total_s": round(sum(r["total_s"] for r in rs) / len(rs), 1),
            "avg_total_s_ok": round(sum(r["total_s"] for r in ok_runs) / len(ok_runs), 1) if ok_runs else 0.0,
            "avg_ttft_s": round(sum(r["ttft_s"] for r in rs) / len(rs), 1),
            "avg_tok_s_active": round(sum(r["tok_s"] for r in rs if r["tok_s"] > 0) / max(1, sum(1 for r in rs if r["tok_s"] > 0)), 1),
            "avg_think_tokens": round(sum(r["think_tokens"] for r in rs) / len(rs), 0),
            "critical_flag_count": sum(len(r["critical_flags"]) for r in rs),
        }

    # Per-sandbox leaders
    sandbox_leaders = {}
    for sb in ALL_SANDBOXES:
        rs = by_sandbox[sb]
        variants = sorted({r["variant"] for r in rs})
        per_variant = {}
        for v in variants:
            vrs = [r for r in rs if r["variant"] == v]
            raw_best = max(vrs, key=lambda x: (x["raw_score"], x["effective_score"], -x["total_s"]))
            eff_best = max(vrs, key=lambda x: (x["effective_score"], x["raw_score"], -x["total_s"]))
            per_variant[v] = {
                "raw_leader": raw_best["model"] if raw_best["raw_score"] > 0 else "none",
                "raw_leader_score": raw_best["raw_score"],
                "effective_leader": eff_best["model"] if eff_best["effective_score"] > 0 else "none",
                "effective_leader_score": eff_best["effective_score"],
                "scores": {
                    r["model"]: {
                        "raw": r["raw_score"],
                        "effective": r["effective_score"],
                        "status": r["status"],
                        "diag": r["diagnostic"],
                        "total_s": r["total_s"],
                        "think_tok": r["think_tokens"],
                        "ans_tok": r["answer_tokens"],
                        "critical_flags": r["critical_flags"],
                        "source_run": r["source_run"],
                        "verdict": r["verdict"],
                    }
                    for r in sorted(vrs, key=lambda x: x["model"])
                },
            }

        overall_per_model = {}
        for m in models:
            mrs = [r for r in rs if r["model"] == m]
            overall_per_model[m] = {
                "avg_raw": round(sum(r["raw_score"] for r in mrs) / len(mrs), 2),
                "avg_effective": round(sum(r["effective_score"] for r in mrs) / len(mrs), 2),
                "avg_total_s": round(sum(r["total_s"] for r in mrs) / len(mrs), 1),
            }
        ov_raw = max(models, key=lambda m: (overall_per_model[m]["avg_raw"], overall_per_model[m]["avg_effective"], -overall_per_model[m]["avg_total_s"]))
        ov_eff = max(models, key=lambda m: (overall_per_model[m]["avg_effective"], overall_per_model[m]["avg_raw"], -overall_per_model[m]["avg_total_s"]))

        sandbox_leaders[sb] = {
            "variants": variants,
            "overall_raw_leader": ov_raw if overall_per_model[ov_raw]["avg_raw"] > 0 else "none",
            "overall_effective_leader": ov_eff if overall_per_model[ov_eff]["avg_effective"] > 0 else "none",
            "overall_per_model": overall_per_model,
            "per_variant": per_variant,
        }

    # spec - goal deltas
    spec_goal_deltas = {"by_model": {}, "by_model_and_sandbox": {}}
    for m in models:
        deltas_raw, deltas_eff, deltas_time, deltas_think = [], [], [], []
        spec_goal_deltas["by_model_and_sandbox"][m] = {}
        for sb in TECHNICAL_SANDBOXES:
            rg = by_key.get((m, sb, "goal"))
            rs_ = by_key.get((m, sb, "spec"))
            if not rg or not rs_:
                continue
            dr = round(rs_["raw_score"] - rg["raw_score"], 2)
            de = round(rs_["effective_score"] - rg["effective_score"], 2)
            dt = round(rs_["total_s"] - rg["total_s"], 1)
            dth = rs_["think_tokens"] - rg["think_tokens"]
            deltas_raw.append(dr)
            deltas_eff.append(de)
            deltas_time.append(dt)
            deltas_think.append(dth)
            spec_goal_deltas["by_model_and_sandbox"][m][sb] = {
                "goal_raw": rg["raw_score"],
                "spec_raw": rs_["raw_score"],
                "delta_raw": dr,
                "goal_effective": rg["effective_score"],
                "spec_effective": rs_["effective_score"],
                "delta_effective": de,
                "goal_total_s": rg["total_s"],
                "spec_total_s": rs_["total_s"],
                "delta_total_s": dt,
                "goal_think": rg["think_tokens"],
                "spec_think": rs_["think_tokens"],
                "delta_think": dth,
                "goal_diag": rg["diagnostic"],
                "spec_diag": rs_["diagnostic"],
            }
        spec_goal_deltas["by_model"][m] = {
            "avg_delta_raw": round(sum(deltas_raw) / len(deltas_raw), 2),
            "avg_delta_effective": round(sum(deltas_eff) / len(deltas_eff), 2),
            "avg_delta_total_s": round(sum(deltas_time) / len(deltas_time), 1),
            "avg_delta_think_tokens": round(sum(deltas_think) / len(deltas_think), 0),
        }

    # Prompt leak fix comparison (v2 vs v3 for bonsai & mellum on 06-08)
    prompt_leak_fix_comparison = {}
    for m in sorted(RERUN_MODELS):
        prompt_leak_fix_comparison[m] = {}
        for sb in DAILY_SANDBOXES:
            b = v2_daily_lookup[(m, sb)]
            a = v3_daily_lookup[(m, sb)]
            prompt_leak_fix_comparison[m][sb] = {
                "v2_raw": b["raw_score"],
                "v3_raw": a["raw_score"],
                "delta_raw": round(a["raw_score"] - b["raw_score"], 2),
                "v2_effective": b["effective_score"],
                "v3_effective": a["effective_score"],
                "delta_effective": round(a["effective_score"] - b["effective_score"], 2),
                "v2_diag": b["diagnostic"],
                "v3_diag": a["diagnostic"],
                "v2_total_s": b["total_s"],
                "v3_total_s": a["total_s"],
                "v2_critical": b["critical_flags"],
                "v3_critical": a["critical_flags"],
                "v2_verdict": b["verdict"],
                "v3_verdict": a["verdict"],
            }

    out = {
        "benchmark_version": "bench_v3_unified",
        "scoring_rules": eval_v2["scoring_rules"],
        "model_summary": model_summary,
        "sandbox_leaders": sandbox_leaders,
        "spec_goal_deltas": spec_goal_deltas,
        "prompt_leak_fix_comparison": prompt_leak_fix_comparison,
        "records": records,
    }
    OUT_EVAL.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_EVAL} ({len(records)} records, {len(models)} models) and {OUT_CSV}.")
    for m, s in model_summary.items():
        tag = " [archived v2]" if s["archived_from_v2"] else ""
        print(
            f"  {m:30s}{tag:14s} ok={s['ok_count']:2d}/{s['total_tasks']} | "
            f"raw={s['avg_raw_score']:.2f} | eff={s['avg_effective_score']:.2f} | "
            f"raw(ans)={s['avg_raw_when_answered']:.2f} | avg_t={s['avg_total_s']:5.1f}s | "
            f"tok/s={s['avg_tok_s_active']:4.1f} | crit={s['critical_flag_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
