#!/usr/bin/env python3
"""Aggregate standalone results/no_thinking/eval.json and split-track unified results/eval.json."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from aggregate_eval import ALL_SANDBOXES, TECHNICAL_SANDBOXES, compute_penalty

RESULTS_DIR = Path("results")
NO_THINK_DIR = RESULTS_DIR / "no_thinking"
EVAL_V3_PATH = RESULTS_DIR / "eval_v3.json"

NT_RAW_EVAL_PATH = NO_THINK_DIR / "blind_eval_raw.json"
NT_KEY_PATH = NO_THINK_DIR / "blind" / "key.json"
NT_SUMMARY_CSV = NO_THINK_DIR / "summary.csv"
NT_OUT_EVAL = NO_THINK_DIR / "eval.json"

OUT_CSV = RESULTS_DIR / "bench_v4_combined_summary.csv"
OUT_EVAL = RESULTS_DIR / "eval.json"

TRACK_MAP = {
    "gemma-4-12b-it-mlx": "non_thinking",
    "gemma-4-e4b-it-mlx": "non_thinking",
    "qwen/qwen3.5-9b [no-think]": "non_thinking",
    "bonsai-27b-mlx [no-think]": "non_thinking",
    "mellum2.1-12b-a2.5b-thinking": "thinking",
    "bonsai-27b-mlx [thinking]": "thinking",
    "qwen/qwen3.5-9b [thinking]": "thinking",
    "ternary-bonsai-2-27b-mlx [thinking]": "thinking",
}

RENAME_V3_MODELS = {
    "qwen/qwen3.5-9b": "qwen/qwen3.5-9b [thinking]",
    "bonsai-27b-mlx": "bonsai-27b-mlx [thinking]",
    "ternary-bonsai-2-27b-mlx": "ternary-bonsai-2-27b-mlx [thinking]",
}

CSV_FIELDS = [
    "track", "model", "base_model", "sandbox", "variant", "source_run",
    "status", "diagnostic", "context_length", "max_context_length",
    "ttft_s", "total_s", "tok_s", "prompt_tokens_est", "think_tokens",
    "answer_tokens", "think_ratio", "raw_score", "effective_score", "error",
]


def summarize_track(records: list[dict]) -> dict:
    models = sorted({r["model"] for r in records})
    by_model: dict[str, list[dict]] = defaultdict(list)
    by_sandbox: dict[str, list[dict]] = defaultdict(list)
    by_key: dict[tuple[str, str, str], dict] = {}
    for r in records:
        by_model[r["model"]].append(r)
        by_sandbox[r["sandbox"]].append(r)
        by_key[(r["model"], r["sandbox"], r["variant"])] = r

    model_summary = {}
    for m in models:
        rs = by_model[m]
        ok_runs = [r for r in rs if r["diagnostic"] == "ok"]
        ans_runs = [r for r in rs if r["answer_tokens"] > 0]
        model_summary[m] = {
            "base_model": rs[0]["base_model"],
            "archived_from_v2": bool(rs[0].get("archived_from_v2", False)),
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
            "avg_tok_s_active": round(
                sum(r["tok_s"] for r in rs if r["tok_s"] > 0) / max(1, sum(1 for r in rs if r["tok_s"] > 0)), 1
            ),
            "avg_think_tokens": round(sum(r["think_tokens"] for r in rs) / len(rs), 0),
            "critical_flag_count": sum(len(r["critical_flags"]) for r in rs),
        }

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

    spec_goal_deltas = {"by_model": {}, "by_model_and_sandbox": {}}
    for m in models:
        dr_list, de_list, dt_list, dth_list = [], [], [], []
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
            dr_list.append(dr)
            de_list.append(de)
            dt_list.append(dt)
            dth_list.append(dth)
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
            "avg_delta_raw": round(sum(dr_list) / len(dr_list), 2),
            "avg_delta_effective": round(sum(de_list) / len(de_list), 2),
            "avg_delta_total_s": round(sum(dt_list) / len(dt_list), 1),
            "avg_delta_think_tokens": round(sum(dth_list) / len(dth_list), 0),
        }

    return {
        "models": models,
        "model_summary": model_summary,
        "sandbox_leaders": sandbox_leaders,
        "spec_goal_deltas": spec_goal_deltas,
    }


def main() -> int:
    eval_v3 = json.loads(EVAL_V3_PATH.read_text(encoding="utf-8"))
    nt_raw_eval = json.loads(NT_RAW_EVAL_PATH.read_text(encoding="utf-8"))
    nt_key = json.loads(NT_KEY_PATH.read_text(encoding="utf-8"))

    nt_csv: dict[tuple[str, str, str], dict] = {}
    with NT_SUMMARY_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            nt_csv[(row["model"], row["sandbox"], row["variant"])] = row

    # 1. Build 26 standalone no-thinking records
    nt_records: list[dict] = []
    for task_key, labels in sorted(nt_key.items()):
        sandbox, variant = task_key.split("__", 1)
        judge_group = nt_raw_eval.get(task_key, {})
        for label, meta in sorted(labels.items()):
            base_model = meta["model"]
            model = f"{base_model} [no-think]"
            row = nt_csv.get((base_model, sandbox, variant), meta)
            j = judge_group.get(label)
            if j is None:
                raise KeyError(f"Missing blind no-think evaluation for {task_key} / {label} ({base_model})")

            crit = list(j.get("critical_flags") or [])
            crit_sum = sum(int(c["score"]) for c in j.get("criteria", []))
            raw_score = float(crit_sum)
            eff_score, reasons = compute_penalty(row, raw_score, crit)

            nt_records.append({
                "track": "non_thinking",
                "model": model,
                "base_model": base_model,
                "thinking_mode": "off",
                "no_think_method": "openai_prefill",
                "sandbox": sandbox,
                "variant": variant,
                "task_key": task_key,
                "blind_label": label,
                "source_run": "no_thinking",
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
            })

    nt_records.sort(key=lambda r: (r["model"], r["sandbox"], r["variant"]))
    assert len(nt_records) == 26, len(nt_records)

    # Save standalone results/no_thinking/eval.json
    nt_summary = summarize_track(nt_records)
    nt_eval_out = {
        "benchmark_version": "no_thinking_v1",
        "no_think_method": "openai_prefill",
        "scoring_rules": eval_v3["scoring_rules"],
        **nt_summary,
        "records": nt_records,
    }
    NT_OUT_EVAL.write_text(json.dumps(nt_eval_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2. Merge v3 (78) + no_thinking (26) -> 104 unified split-track records
    all_records: list[dict] = []
    for r in eval_v3["records"]:
        base_m = r["model"]
        label_m = RENAME_V3_MODELS.get(base_m, base_m)
        track = TRACK_MAP[label_m]
        rec = dict(r)
        rec["base_model"] = base_m
        rec["model"] = label_m
        rec["track"] = track
        rec["thinking_mode"] = "on" if track == "thinking" else "native_off"
        rec["no_think_method"] = ""
        all_records.append(rec)

    all_records.extend(nt_records)
    all_records.sort(key=lambda r: (r["track"], r["model"], r["sandbox"], r["variant"]))
    assert len(all_records) == 104, len(all_records)

    # Write combined CSV
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for r in all_records:
            writer.writerow(r)

    non_thinking_records = [r for r in all_records if r["track"] == "non_thinking"]
    thinking_records = [r for r in all_records if r["track"] == "thinking"]
    assert len(non_thinking_records) == 52, len(non_thinking_records)
    assert len(thinking_records) == 52, len(thinking_records)

    tracks = {
        "non_thinking": summarize_track(non_thinking_records),
        "thinking": summarize_track(thinking_records),
    }

    # 3. Direct Thinking ON vs OFF comparison for qwen/qwen3.5-9b & bonsai-27b-mlx
    by_key = {(r["model"], r["sandbox"], r["variant"]): r for r in all_records}
    thinking_toggle_comparison = {}
    for base in ("qwen/qwen3.5-9b", "bonsai-27b-mlx"):
        on_name = f"{base} [thinking]"
        off_name = f"{base} [no-think]"
        on_sum = tracks["thinking"]["model_summary"][on_name]
        off_sum = tracks["non_thinking"]["model_summary"][off_name]
        per_task = {}
        for sb in ALL_SANDBOXES:
            for v in ("goal", "spec"):
                r_on = by_key.get((on_name, sb, v))
                r_off = by_key.get((off_name, sb, v))
                if not r_on or not r_off:
                    continue
                per_task[f"{sb}__{v}"] = {
                    "on_raw": r_on["raw_score"],
                    "off_raw": r_off["raw_score"],
                    "delta_raw": round(r_off["raw_score"] - r_on["raw_score"], 2),
                    "on_effective": r_on["effective_score"],
                    "off_effective": r_off["effective_score"],
                    "delta_effective": round(r_off["effective_score"] - r_on["effective_score"], 2),
                    "on_total_s": r_on["total_s"],
                    "off_total_s": r_off["total_s"],
                    "delta_total_s": round(r_off["total_s"] - r_on["total_s"], 1),
                    "on_diag": r_on["diagnostic"],
                    "off_diag": r_off["diagnostic"],
                    "on_think": r_on["think_tokens"],
                    "off_think": r_off["think_tokens"],
                    "off_ans": r_off["answer_tokens"],
                }
        thinking_toggle_comparison[base] = {
            "summary": {
                "on_ok": f"{on_sum['ok_count']}/13",
                "off_ok": f"{off_sum['ok_count']}/13",
                "on_raw": on_sum["avg_raw_score"],
                "off_raw": off_sum["avg_raw_score"],
                "delta_raw": round(off_sum["avg_raw_score"] - on_sum["avg_raw_score"], 2),
                "on_effective": on_sum["avg_effective_score"],
                "off_effective": off_sum["avg_effective_score"],
                "delta_effective": round(off_sum["avg_effective_score"] - on_sum["avg_effective_score"], 2),
                "on_avg_s": on_sum["avg_total_s"],
                "off_avg_s": off_sum["avg_total_s"],
                "delta_avg_s": round(off_sum["avg_total_s"] - on_sum["avg_total_s"], 1),
                "on_tok_s": on_sum["avg_tok_s_active"],
                "off_tok_s": off_sum["avg_tok_s_active"],
            },
            "per_task": per_task,
        }

    unified = {
        "benchmark_version": "bench_v4_split_tracks",
        "no_think_method": "openai_prefill",
        "scoring_rules": eval_v3["scoring_rules"],
        "tracks": tracks,
        "thinking_toggle_comparison": thinking_toggle_comparison,
        "prompt_leak_fix_comparison": eval_v3.get("prompt_leak_fix_comparison", {}),
        "records": all_records,
    }
    OUT_EVAL.write_text(json.dumps(unified, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Wrote {NT_OUT_EVAL} (26 records), {OUT_EVAL} (104 records), {OUT_CSV}.")
    for tname in ("non_thinking", "thinking"):
        print(f"\n=== TRACK: {tname} ===")
        for m, s in sorted(tracks[tname]["model_summary"].items(), key=lambda x: -x[1]["avg_effective_score"]):
            print(
                f"  {m:36s} ok={s['ok_count']:2d}/13 | raw={s['avg_raw_score']:.2f} | "
                f"eff={s['avg_effective_score']:.2f} | raw(ans)={s['avg_raw_when_answered']:.2f} | "
                f"avg_t={s['avg_total_s']:5.1f}s | tok/s={s['avg_tok_s_active']:4.1f} | crit={s['critical_flag_count']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
