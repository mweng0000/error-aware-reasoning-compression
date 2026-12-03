"""Offline tests for the checkpoint-only collection controller."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from compression import CHECKPOINT_PROMPT_VERSION
from generate_missing_checkpoints import (
    metrics,
    source_configuration,
    valid_reusable_checkpoints,
)


class CheckpointCollectionTests(unittest.TestCase):
    def test_source_configuration_preserves_checkpoint_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / "run_metadata.json").write_text(
                json.dumps(
                    {
                        "loaded_model_identifier": "model.gguf",
                        "configuration": {
                            "checkpoint_generation": {"temperature": 0.6, "max_tokens": 2048, "stream": False},
                            "checkpoint_retry_generation": {"temperature": 0.6, "max_tokens": 1024, "stream": False},
                        },
                        "experiment_signature": {"prompt_versions": {"checkpoint": CHECKPOINT_PROMPT_VERSION}},
                    }
                ),
                encoding="utf-8",
            )
            primary, retry, model = source_configuration(run)
        self.assertEqual(primary.max_tokens, 2048)
        self.assertIsNotNone(retry)
        self.assertEqual(retry.max_tokens, 1024)
        self.assertEqual(model, "model.gguf")

    def test_only_valid_compatible_checkpoint_is_reusable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            checkpoint_path = run / "checkpoint.json"
            checkpoint_path.write_text("{}", encoding="utf-8")
            primary = {"temperature": 0.6, "max_tokens": 2048, "stream": False}
            retry = {"temperature": 0.6, "max_tokens": 1024, "stream": False}
            checkpoint = {
                "stage_status": "completed",
                "checkpoint_valid": True,
                "checkpoint_reasoning": "partial reasoning",
                "prompt_version": CHECKPOINT_PROMPT_VERSION,
                "attempts": [
                    {"generation_parameters": primary},
                    {"generation_parameters": retry},
                ],
            }
            (run / "experiment_results.jsonl").write_text(
                json.dumps(
                    {
                        "problem_id": "p",
                        "model_identifier": "model.gguf",
                        "checkpoint": checkpoint,
                        "artifact_paths": {"checkpoint": str(checkpoint_path)},
                    }
                ) + "\n",
                encoding="utf-8",
            )
            from config import GenerationConfig

            reusable = valid_reusable_checkpoints(
                [run],
                "model.gguf",
                GenerationConfig(**primary),
                GenerationConfig(**retry),
            )
        self.assertEqual(set(reusable), {"p"})

    def test_metrics_separate_reused_and_generated_cost(self) -> None:
        rows = [
            {"problem_id": "a", "checkpoint_valid": True, "source_kind": "reused_stage2_checkpoint"},
            {
                "problem_id": "b",
                "checkpoint_valid": True,
                "source_kind": "generated_checkpoint",
                "prompt_tokens": 10,
                "completion_tokens": 100,
                "elapsed_seconds": 2.0,
            },
        ]
        report = metrics(rows, 500)
        self.assertEqual(report["reused_checkpoint_count"], 1)
        self.assertEqual(report["new_checkpoint_request_count"], 1)
        self.assertEqual(report["new_checkpoint_completion_tokens"], 100)


if __name__ == "__main__":
    unittest.main()
