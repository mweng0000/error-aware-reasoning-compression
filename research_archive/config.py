"""Configuration objects shared by the Stage 1 and Stage 2 experiments."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class GenerationConfig:
    """Settings sent to the llama.cpp OpenAI-compatible endpoint."""

    temperature: float = 0.6
    max_tokens: int = 16384
    stream: bool = False
    seed: int | None = None
    thinking_budget_tokens: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            key: value
            for key, value in asdict(self).items()
            if value is not None
        }


@dataclass(frozen=True)
class ExperimentConfig:
    """All settings needed to reproduce a baseline run."""

    dataset_id: str = "HuggingFaceH4/MATH-500"
    dataset_split: str = "test"
    dataset_cache_path: Path = PROJECT_ROOT / "data" / "math500.jsonl"
    results_dir: Path = PROJECT_ROOT / "results" / "baseline"
    base_url: str = "http://127.0.0.1:8080"
    request_timeout_seconds: float = 600.0
    num_problems: int = 20
    seed: int = 42
    model_id: str | None = None
    generation: GenerationConfig = field(default_factory=GenerationConfig)

    @property
    def selection_path(self) -> Path:
        return (
            self.dataset_cache_path.parent
            / f"selection_seed_{self.seed}_n_{self.num_problems}.json"
        )

    @property
    def result_stem(self) -> str:
        return f"baseline_seed_{self.seed}_n_{self.num_problems}"

    @property
    def results_jsonl_path(self) -> Path:
        return self.results_dir / f"{self.result_stem}.jsonl"

    @property
    def summary_csv_path(self) -> Path:
        return self.results_dir / f"{self.result_stem}_summary.csv"

    @property
    def metrics_json_path(self) -> Path:
        return self.results_dir / f"{self.result_stem}_metrics.json"

    @property
    def run_metadata_path(self) -> Path:
        return self.results_dir / f"{self.result_stem}_run_metadata.json"

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["dataset_cache_path"] = str(self.dataset_cache_path)
        data["results_dir"] = str(self.results_dir)
        data["selection_path"] = str(self.selection_path)
        return data


@dataclass(frozen=True)
class CompressionExperimentConfig:
    """Configuration for the paired Stage 2 compression experiment."""

    dataset_id: str = "HuggingFaceH4/MATH-500"
    dataset_split: str = "test"
    dataset_cache_path: Path = PROJECT_ROOT / "data" / "math500.jsonl"
    results_root: Path = PROJECT_ROOT / "results" / "compression"
    base_url: str = "http://127.0.0.1:8080"
    request_timeout_seconds: float = 600.0
    num_problems: int = 5
    seed: int = 42
    model_id: str | None = None
    checkpoint_generation: GenerationConfig = field(
        default_factory=lambda: GenerationConfig(max_tokens=2048)
    )
    checkpoint_retry_generation: GenerationConfig | None = field(
        default_factory=lambda: GenerationConfig(max_tokens=1024)
    )
    detection_generation: GenerationConfig = field(
        default_factory=lambda: GenerationConfig(max_tokens=2048)
    )
    summary_generation: GenerationConfig = field(
        default_factory=lambda: GenerationConfig(max_tokens=2048)
    )
    summary_text_token_budget: int = 256
    continuation_generation: GenerationConfig = field(
        default_factory=lambda: GenerationConfig(max_tokens=4096)
    )
    include_correction_only: bool = False
    auxiliary_fallback_enabled: bool = True
    summary_regeneration_enabled: bool = True
    evaluation_mode: str = "math500"

    @property
    def selection_path(self) -> Path:
        prefix = (
            "controlled_selection"
            if self.evaluation_mode == "controlled_errors"
            else "selection"
        )
        return (
            self.dataset_cache_path.parent
            / f"{prefix}_seed_{self.seed}_n_{self.num_problems}.json"
        )

    def run_dir(self, fingerprint: str) -> Path:
        return (
            self.results_root
            / f"run_seed_{self.seed}_n_{self.num_problems}_{fingerprint[:12]}"
        )

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["dataset_cache_path"] = str(self.dataset_cache_path)
        data["results_root"] = str(self.results_root)
        data["selection_path"] = str(self.selection_path)
        return data
