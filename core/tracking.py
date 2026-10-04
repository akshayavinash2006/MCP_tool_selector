"""Experiment tracking: every run records its config, metrics and git commit hash.

Runs are always written to ``results/runs/<run_id>/``. Additionally they are logged to
MLflow (default, local sqlite store) or Weights & Biases, chosen by ``tracking.backend``.
Tracking failures never abort an experiment.
"""

from __future__ import annotations

import json
import subprocess
import time
import uuid
import warnings
from pathlib import Path
from typing import Any

import yaml

from core.paths import RESULTS, ROOT, ensure


def git_commit_hash() -> str:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except Exception:
        return "no-git-commit"


def new_run_id(config_name: str) -> str:
    return f"{time.strftime('%Y%m%d-%H%M%S')}_{config_name}_{uuid.uuid4().hex[:6]}"


def _flatten(d: dict, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


class Tracker:
    def __init__(self, cfg: dict[str, Any], stage: str = "", run_id: str | None = None, experiment: str = "tool-retrieval",
                 extra_meta: dict[str, Any] | None = None):
        self.cfg = cfg
        self.stage = stage
        self.run_id = run_id or new_run_id(f"{stage}_{cfg.get('name', 'run')}" if stage else cfg.get("name", "run"))
        self.commit = git_commit_hash()
        self.dir = ensure(RESULTS / "runs" / self.run_id)
        self.backend = (cfg.get("tracking") or {}).get("backend", "none")
        self._rows_fh = open(self.dir / "rows.jsonl", "a", encoding="utf-8")
        (self.dir / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        meta = {"run_id": self.run_id, "stage": stage, "config_name": cfg.get("name"), "commit_hash": self.commit,
                "started": time.time(), **(extra_meta or {})}
        (self.dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        self._mlflow = None
        self._wandb = None
        try:
            if self.backend == "mlflow":
                import mlflow

                uri = (cfg.get("tracking") or {}).get("uri") or f"sqlite:///{(RESULTS / 'mlflow.db').as_posix()}"
                mlflow.set_tracking_uri(uri)
                mlflow.set_experiment(experiment)
                mlflow.start_run(run_name=self.run_id, tags={"stage": stage})
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    mlflow.log_params({k: str(v)[:250] for k, v in _flatten(cfg).items()})
                mlflow.set_tag("commit_hash", self.commit)
                self._mlflow = mlflow
            elif self.backend == "wandb":
                import wandb

                self._wandb = wandb.init(project=experiment, name=self.run_id, config=cfg)
                self._wandb.summary["commit_hash"] = self.commit
        except Exception as exc:  # tracking is best-effort
            print(f"[tracking] {self.backend} disabled: {exc}")
            self._mlflow = self._wandb = None

    def log_row(self, row: dict[str, Any]) -> None:
        row = {"run_id": self.run_id, "config_name": self.cfg.get("name"), **row, "commit_hash": self.commit}
        row["config_name"] = row.get("config_name") or self.cfg.get("name")
        self._rows_fh.write(json.dumps(row, default=str) + "\n")
        self._rows_fh.flush()

    def log_metrics(self, metrics: dict[str, float], step: int | None = None) -> None:
        clean = {k.replace("@", "_at_"): float(v) for k, v in metrics.items() if isinstance(v, (int, float))}
        path = self.dir / "metrics.json"
        existing = json.loads(path.read_text()) if path.exists() else {}
        existing.update(metrics)
        path.write_text(json.dumps(existing, indent=2, default=str), encoding="utf-8")
        try:
            if self._mlflow:
                self._mlflow.log_metrics(clean, step=step)
            if self._wandb:
                self._wandb.log(clean, step=step)
        except Exception as exc:
            print(f"[tracking] metric logging failed: {exc}")

    def log_artifact(self, path: Path) -> None:
        try:
            if self._mlflow:
                self._mlflow.log_artifact(str(path))
        except Exception:
            pass

    def close(self) -> None:
        self._rows_fh.close()
        try:
            if self._mlflow:
                self._mlflow.log_artifact(str(self.dir / "rows.jsonl"))
                self._mlflow.end_run()
            if self._wandb:
                self._wandb.finish()
        except Exception:
            pass

    def __enter__(self) -> "Tracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
