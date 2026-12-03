"""Restore exact duplicate historical paths omitted from the published archive."""
+import json
+import shutil
+from pathlib import Path
+root = Path(__file__).resolve().parent
+items = json.loads((root / "archive_manifest.json").read_text(encoding="utf-8"))["duplicates_omitted"]
+for missing, retained in items:
+    target = root / missing
+    if target.exists():
+        continue
+    target.parent.mkdir(parents=True, exist_ok=True)
+    shutil.copyfile(root / retained, target)
+print(f"Restored {len(items)} duplicate paths where absent")
+