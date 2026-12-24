"""Record benchmark file hashes. Review the diff: changing an evaluator invalidates old results."""

import json

from nhanviencuatoi.benchmark.runner import file_hashes
from nhanviencuatoi.resources import benchmarks_root

target = benchmarks_root() / "manifest.json"
target.write_text(json.dumps(file_hashes(), indent=1) + "\n", encoding="utf-8")
print(f"{target}: {len(file_hashes())} files")
