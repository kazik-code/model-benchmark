#!/usr/bin/env python3
"""Join blind rubric scores, key.json, and bench_v2_summary.csv into eval.json."""

import csv
import json
from collections import defaultdict
from pathlib import Path

RESULTS_DIR = Path("results")
RAW_EVAL_PATH = RESULTS_DIR / "blind_eval_raw.json"
KEY_PATH = RESULTS_DIR / "blind_all" / "key.json"
SUMMARY_CSV = RESULTS_DIR / "bench_v2_summary.csv"
OUT_EVAL = RESULTS_DIR / "eval.json"

TECHNICAL_SANDBOXES = [
    "01_cpp_debug",
    "02_cpp_direction",
    "03_stm32_debug",
    "04_stm32_direction",
    "05_esp_architecture",
]
ALL_SANDBOXES = TECHNICAL_SANDBOXES + [
    "06_daily_study_plan",
    "07_daily_readme",
    "08_daily_email_lecturer",
]


def compute_penalty(row: dict, raw_score: float, critical_flags: list[str]) -> tuple[float, list[str]]:
    status = row["status"]
    diag = row["diagnostic"]
    ans_tok = int(row["answer_tokens"])
    think_tok = int(row["think_tokens"])
    total_s = float(row["total_s"])
    think_ratio = float(row["think_ratio"])

    reasons: list[str] = []
    if ans_tok == 0:
        reasons.append(f"zero_answer({diag or status})->0.0")
        return 0.0, reasons

    score = float(raw_score)
    if status == "length":
        score -= 4.0
        reasons.append("length_truncated(-4.0)")
    elif status == "timeout":
        score -= 4.0
        reasons.append("timeout_partial(-4.0)")
    elif status != "stop":
        score -= 4.0
        reasons.append(f"{status}(-4.0)")

    for flag in critical_flags:
        score -= 2.0
        reasons.append(f"critical:{flag}(-2.0)")

    if total_s > 300.0:
        score -= 2.5
        reasons.append(f"time>{300}s({total_s:.1f}s,-2.5)")
    elif total_s > 180.0:
        score -= 1.0
        reasons.append(f"time>{180}s({total_s:.1f}s,-1.0)")

    if think_tok > 3000 and think_ratio > 6.0:
        score -= 0.5
        reasons.append(f"think_overhead(think={think_tok},ratio={think_ratio},-0.5)")

    return round(max(0.0, min(10.0, score)), 2), reasons


def main() -> int:
    raw_eval = json.loads(RAW_EVAL_PATH.read_text(encoding="utf-8"))
    key_map = json.loads(KEY_PATH.read_text(encoding="utf-8"))

    csv_lookup: dict[tuple[str, str, str], dict] = {}
    with SUMMARY_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            csv_lookup[(row["model"], row["sandbox"], row["variant"])] = row

    records: list[dict] = []
    models_set: set[str] = set()

    for task_key, labels in sorted(key_map.items()):
        sandbox, variant = task_key.split("__", 1)
        judge_group = raw_eval.get(task_key, {})
        for label, meta in sorted(labels.items()):
            model = meta["model"]
            models_set.add(model)
            row = csv_lookup.get((model, sandbox, variant), meta)
            j = judge_group.get(label)
            if j is None:
                raise KeyError(f"Missing blind evaluation for {task_key} / {label}")

            raw_score = float(j["raw_score"])
            crit = list(j.get("critical_flags") or [])
            eff_score, reasons = compute_penalty(row, raw_score, crit)

            # Verify criteria sum sanity
            crit_sum = sum(int(c["score"]) for c in j.get("criteria", []))
            if abs(crit_sum - raw_score) > 1e-6:
                raw_score = float(crit_sum)
                eff_score, reasons = compute_penalty(row, raw_score, crit)

            records.append({
                "model": model,
                "sandbox": sandbox,
                "variant": variant,
                "task_key": task_key,
                "blind_label": label,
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
            })

    models = sorted(models_set)
    by_model: dict[str, list[dict]] = defaultdict(list)
    by_sandbox: dict[str, list[dict]] = defaultdict(list)
    by_key: dict[tuple[str, str, str], dict] = {}
    for r in records:
        by_model[r["model"]].append(r)
        by_sandbox[r["sandbox"]].append(r)
        by_key[(r["model"], r["sandbox"], r["variant"])] = r

    # Model overview
    model_summary = {}
    for m in models:
        rs = by_model[m]
        ok_runs = [r for r in rs if r["diagnostic"] == "ok"]
        ans_runs = [r for r in rs if r["answer_tokens"] > 0]
        model_summary[m] = {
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

    # spec - goal delta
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

    out = {
        "scoring_rules": {
            "raw_scale": "0-10 (5 criteria x 2 pts)",
            "zero_answer": "effective_score = 0.0",
            "status_length_or_timeout_partial": "-4.0",
            "critical_flag": "-2.0 each",
            "time_180_to_300s": "-1.0",
            "time_gt_300s": "-2.5",
            "heavy_think_overhead_gt_3000tok_and_ratio_gt_6": "-0.5",
        },
        "model_summary": model_summary,
        "sandbox_leaders": sandbox_leaders,
        "spec_goal_deltas": spec_goal_deltas,
        "records": records,
    }
    OUT_EVAL.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_EVAL} with {len(records)} records.")
    for m, s in model_summary.items():
        print(
            f"  {m:30s} ok={s['ok_count']:2d}/{s['total_tasks']} | "
            f"raw={s['avg_raw_score']:.2f} | eff={s['avg_effective_score']:.2f} | "
            f"raw(ans)={s['avg_raw_when_answered']:.2f} | avg_t={s['avg_total_s']:.1f}s | crit={s['critical_flag_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
