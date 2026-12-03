"""Export representative complete calibration reasoning without editing the source cache."""
from __future__ import annotations

import json

from .run_calibration import HERE

IDS = ("relative_speed_02", "relative_speed_03", "modular_power_02", "modular_power_03", "reciprocal_fuel_01")


def main() -> None:
    lines = ["# Representative complete calibration traces", "",
             "These are verbatim model reasoning and final response fields from the atomically cached requests. The JSON caches also retain the full raw API responses.", ""]
    for ident in IDS:
        record = json.loads((HERE / "calibration_responses" / f"{ident}.json").read_text(encoding="utf-8"))
        response = record["response"]
        if response["truncated"] or not response["final_content"]:
            raise ValueError(f"Selected trace is incomplete: {ident}")
        lines.extend([f"## {ident}", "", "### Reasoning", "", "````text",
                      response["reasoning_content"] or "[No separate reasoning field]", "````", "",
                      "### Final response", "", "````text", response["final_content"], "````", ""])
    (HERE / "representative_traces.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported {len(IDS)} complete traces")


if __name__ == "__main__":
    main()
