#!/usr/bin/env python3
"""CI consistency guard for the dual-platform source tree.

Checks:
  1. files that are intentionally shared between the 1.21.1 root project and
     forge-1.20.1 are byte-identical;
  2. version numbers agree across gradle.properties, forge build.gradle,
     CHANGELOG.md and the README release badge;
  3. zh_cn/en_us language files have the same key sets.

Run locally: python3 tools/check_sync.py
"""
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORGE = ROOT / "forge-1.20.1"

# Files that must stay identical; loader-specific files are intentionally excluded.
SHARED = [
    "cn/furina/ae2split/content/LoopCoreType.java",
    "cn/furina/ae2split/content/SplitComponentBlock.java",
    "cn/furina/ae2split/content/SplitComponentType.java",
    "cn/furina/ae2split/mixin/CraftingCalculationMixin.java",
    "cn/furina/ae2split/mixin/CraftingCpuLogicMixin.java",
    "cn/furina/ae2split/mixin/CraftingServiceMixin.java",
    "cn/furina/ae2split/mixin/CraftingTreeNodeMixin.java",
    "cn/furina/ae2split/mixin/CraftingTreeProcessMixin.java",
    "cn/furina/ae2split/split/LoopCalcAccess.java",
    "cn/furina/ae2split/split/LoopCoreManager.java",
    "cn/furina/ae2split/split/LoopNodeAccess.java",
    "cn/furina/ae2split/split/ParallelScheme.java",
    "cn/furina/ae2split/split/SplitCpuAccess.java",
    "cn/furina/ae2split/split/SplitCpuHandle.java",
]


def read_prop(path: Path, key: str) -> str | None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip()
    return None


def main() -> int:
    errors: list[str] = []

    for rel in SHARED:
        a = ROOT / "src/main/java" / rel
        b = FORGE / "src/main/java" / rel
        if not a.is_file() or not b.is_file():
            errors.append(f"missing shared file: {rel} (root={a.is_file()}, forge={b.is_file()})")
            continue
        left = a.read_text(encoding="utf-8").splitlines()
        right = b.read_text(encoding="utf-8").splitlines()
        if left != right:
            diff = "\n".join(
                difflib.unified_diff(left, right, fromfile=f"1.21.1/{rel}", tofile=f"1.20.1/{rel}", lineterm="")
            )
            errors.append(f"shared file differs, sync both copies:\n{diff}")

    versions: dict[str, str | None] = {
        "root gradle.properties": read_prop(ROOT / "gradle.properties", "mod_version"),
        "forge gradle.properties": read_prop(FORGE / "gradle.properties", "mod_version"),
    }
    build_gradle = (FORGE / "build.gradle").read_text(encoding="utf-8")
    match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', build_gradle)
    versions["forge build.gradle"] = match.group(1) if match else None

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"(?m)^## \[([^\]]+)\]", changelog)
    versions["CHANGELOG.md"] = match.group(1) if match else None

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    match = re.search(r"Release-v([0-9][0-9.]*)", readme)
    versions["README badge"] = match.group(1) if match else None

    unique = {v for v in versions.values() if v}
    if len(unique) != 1 or any(v is None for v in versions.values()):
        errors.append("version mismatch: " + ", ".join(f"{k}={v}" for k, v in versions.items()))

    for lang_root in (ROOT, FORGE):
        lang_dir = lang_root / "src/main/resources/assets/ae2_split_cpu/lang"
        en = __import__("json").loads((lang_dir / "en_us.json").read_text(encoding="utf-8"))
        zh = __import__("json").loads((lang_dir / "zh_cn.json").read_text(encoding="utf-8"))
        missing_zh = sorted(set(en) - set(zh))
        missing_en = sorted(set(zh) - set(en))
        if missing_zh or missing_en:
            errors.append(
                f"lang key mismatch in {lang_dir}: missing zh={missing_zh}, missing en={missing_en}"
            )

    if errors:
        print("Consistency check FAILED:\n")
        for err in errors:
            print(err)
            print()
        return 1

    print("Consistency check OK: shared sources identical, versions=" + str(unique.pop()) + ", lang keys aligned")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
