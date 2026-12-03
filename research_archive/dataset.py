"""MATH-500 caching and deterministic problem selection."""

from __future__ import annotations

import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from datasets import load_dataset


REQUIRED_FIELDS = {"problem", "solution", "answer", "subject", "level", "unique_id"}


class DatasetError(RuntimeError):
    """Raised when the local dataset cache or selection is invalid."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_record(record: dict[str, Any], line_number: int | None = None) -> None:
    missing = REQUIRED_FIELDS.difference(record)
    if missing:
        location = f" on line {line_number}" if line_number is not None else ""
        raise DatasetError(f"Dataset record{location} is missing fields: {sorted(missing)}")
    if not str(record["unique_id"]).strip():
        raise DatasetError("Dataset record has an empty unique_id")
    if not str(record["problem"]).strip():
        raise DatasetError(f"Problem {record['unique_id']!r} has empty problem text")


def _write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def _write_jsonl_atomic(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def read_cached_dataset(cache_path: Path) -> list[dict[str, Any]]:
    """Read and validate an existing JSONL cache."""

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    try:
        with cache_path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise DatasetError(f"Dataset line {line_number} is not a JSON object")
                _validate_record(record, line_number)
                problem_id = str(record["unique_id"])
                if problem_id in seen_ids:
                    raise DatasetError(f"Duplicate unique_id in cache: {problem_id}")
                seen_ids.add(problem_id)
                records.append(record)
    except (OSError, json.JSONDecodeError) as exc:
        raise DatasetError(f"Could not read dataset cache {cache_path}: {exc}") from exc

    if not records:
        raise DatasetError(f"Dataset cache is empty: {cache_path}")
    return records


def load_or_download_dataset(
    dataset_id: str,
    split: str,
    cache_path: Path,
) -> list[dict[str, Any]]:
    """Reuse a valid local JSONL cache, otherwise download and cache the dataset."""

    if cache_path.exists():
        return read_cached_dataset(cache_path)

    downloaded = load_dataset(dataset_id, split=split)
    records = [dict(row) for row in downloaded]
    if not records:
        raise DatasetError(f"Downloaded dataset {dataset_id!r} split {split!r} is empty")
    for record in records:
        _validate_record(record)
    _write_jsonl_atomic(cache_path, records)
    return records


def select_problems(
    records: list[dict[str, Any]],
    num_problems: int,
    seed: int,
    selection_path: Path,
    dataset_id: str,
    split: str,
) -> list[dict[str, Any]]:
    """Create or reuse a deterministic selection manifest.

    The manifest stores both IDs and original dataset indices so future stages can
    use exactly the same sample and order.
    """

    if num_problems < 1:
        raise DatasetError("num_problems must be at least 1")
    if num_problems > len(records):
        raise DatasetError(
            f"Requested {num_problems} problems, but the cache contains {len(records)}"
        )

    records_by_id = {str(record["unique_id"]): record for record in records}
    if selection_path.exists():
        try:
            manifest = json.loads(selection_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DatasetError(f"Could not read selection manifest: {exc}") from exc

        expected = {
            "dataset_id": dataset_id,
            "split": split,
            "seed": seed,
            "num_problems": num_problems,
        }
        for key, expected_value in expected.items():
            if manifest.get(key) != expected_value:
                raise DatasetError(
                    f"Selection manifest setting {key!r} does not match the current run"
                )
        selected_ids = manifest.get("selected_problem_ids")
        if not isinstance(selected_ids, list) or len(selected_ids) != num_problems:
            raise DatasetError("Selection manifest has an invalid selected_problem_ids list")
        missing_ids = [str(item) for item in selected_ids if str(item) not in records_by_id]
        if missing_ids:
            raise DatasetError(
                f"Selection manifest refers to IDs absent from the cache: {missing_ids}"
            )
        return [records_by_id[str(problem_id)] for problem_id in selected_ids]

    rng = random.Random(seed)
    selected_indices = rng.sample(range(len(records)), k=num_problems)
    selected = [records[index] for index in selected_indices]
    manifest = {
        "schema_version": 1,
        "created_at": _utc_now(),
        "dataset_id": dataset_id,
        "split": split,
        "dataset_record_count": len(records),
        "seed": seed,
        "num_problems": num_problems,
        "selection_method": "python_random_sample_without_replacement",
        "selected_dataset_indices": selected_indices,
        "selected_problem_ids": [str(record["unique_id"]) for record in selected],
    }
    _write_json_atomic(selection_path, manifest)
    return selected
