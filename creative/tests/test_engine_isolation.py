# -*- coding: utf-8 -*-
"""المحرك القديم ما اتلمسش + لسه بيشتغل.

القفل (engine-lock.json) بيتحدّث بقرار واعي لو المحرك اتغيّر، مش تلقائي.
"""
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = Path(__file__).resolve().parent / "engine-lock.json"


def _hash_tree():
    out = {}
    for p in sorted((ROOT / "engine").rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".json", ".sh", ".md"):
            out[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    for extra in ("scripts/check_sensitive.py", "params/okardia.json"):
        p = ROOT / extra
        if p.exists():
            out[extra] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


class IsolationTest(unittest.TestCase):
    def test_engine_files_unchanged(self):
        current = _hash_tree()
        if not LOCK.exists():
            LOCK.write_text(json.dumps(current, indent=2, sort_keys=True), encoding="utf-8")
            self.skipTest("اتعمل قفل المحرك لأول مرة")
        raw = json.loads(LOCK.read_text(encoding="utf-8"))
        locked = {k: v for k, v in raw.items() if not k.startswith("_")}
        changed = [k for k in locked if current.get(k) != locked[k]]
        added = [k for k in current if k not in locked]
        self.assertEqual(changed, [], f"ملفات المحرك اتغيرت: {changed}")
        self.assertEqual(added, [], f"ملفات جديدة في المحرك: {added}")

    def test_old_preflight_still_renders(self):
        out = Path(tempfile.mkdtemp(prefix="creative-static-"))
        r = subprocess.run(["python3", str(ROOT / "engine" / "preflight.py"),
                            str(ROOT / "projects" / "example" / "project.json"),
                            "--out", str(out), "--preview"],
                           cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        pngs = list(out.glob("*.png"))
        self.assertEqual(len(pngs), 4, [p.name for p in pngs])
        self.assertTrue((out / "summary.json").exists())


if __name__ == "__main__":
    unittest.main()
