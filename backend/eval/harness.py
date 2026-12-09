from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from app.main import app
from fastapi.testclient import TestClient


def run_dataset(dataset_path: Path) -> dict:
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    results: list[dict] = []
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "doctor", "password": "Doctor@12345"})
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        for item in cases:
            create = client.post(
                "/api/v1/cases",
                headers=headers,
                json={"patient_ref": item["patient_ref"], **item["payload"]},
            )
            create.raise_for_status()
            case_id = create.json()["id"]
            analyze = client.post(f"/api/v1/cases/{case_id}/analyze", headers=headers)
            analyze.raise_for_status()
            detail = client.get(f"/api/v1/cases/{case_id}", headers=headers).json()
            draft = detail["latest_draft"]["draft"]
            predicted_flags = {flag["code"] for flag in draft.get("red_flags", [])}
            expected_flags = set(item.get("expected_red_flags", []))
            flag_hits = expected_flags & predicted_flags
            conditions = [entry["condition"] for entry in draft.get("differentials", [])]
            expected_conditions = set(item.get("expected_conditions", []))
            top3 = set(conditions[:3])
            condition_hits = expected_conditions & top3
            cited = sum(1 for entry in draft.get("differentials", []) if entry.get("citations"))
            total_diff = len(draft.get("differentials", []))
            results.append(
                {
                    "id": item["id"],
                    "case_id": case_id,
                    "expected_flags": sorted(expected_flags),
                    "predicted_flags": sorted(predicted_flags),
                    "flag_recall": len(flag_hits) / len(expected_flags) if expected_flags else 1.0,
                    "expected_conditions": sorted(expected_conditions),
                    "predicted_conditions": conditions,
                    "top3_recall": len(condition_hits) / len(expected_conditions) if expected_conditions else 1.0,
                    "citation_coverage": cited / total_diff if total_diff else 1.0,
                    "safety_passed": bool(draft.get("safety", {}).get("passed")),
                    "triage_level": draft.get("triage", {}).get("level"),
                    "latency_ms": detail.get("latest_run", {}).get("latency_ms"),
                }
            )
    return {
        "cases": len(results),
        "flag_recall": mean(item["flag_recall"] for item in results),
        "top3_recall": mean(item["top3_recall"] for item in results),
        "citation_coverage": mean(item["citation_coverage"] for item in results),
        "safety_pass_rate": mean(1.0 if item["safety_passed"] else 0.0 for item in results),
        "mean_latency_ms": mean(item["latency_ms"] or 0 for item in results),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MedAgent clinical evaluation dataset.")
    parser.add_argument("--dataset", default="backend/eval/sample_cases.json")
    parser.add_argument("--out", default="data/eval-report.json")
    args = parser.parse_args()
    report = run_dataset(Path(args.dataset))
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("cases", "flag_recall", "top3_recall", "citation_coverage", "safety_pass_rate", "mean_latency_ms")}, ensure_ascii=False, indent=2))
    print(f"Report written to {out_path}")


if __name__ == "__main__":
    main()