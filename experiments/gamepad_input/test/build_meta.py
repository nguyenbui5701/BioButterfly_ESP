Import("env")
import hashlib
import json
import subprocess
from pathlib import Path

root = Path(env.subst("$PROJECT_DIR"))
report = root / "evidence" / "GP-HW-001.md"
admission = root / "evidence" / "g0_admission.json"
if not report.is_file() or not admission.is_file():
    raise RuntimeError("G0 BLOCKED: GP-HW-001 R1 requires explicit SA documentary disposition")
record = json.loads(admission.read_text(encoding="utf-8"))
# Hash the canonical tracked report; Windows checkout CRLF conversion is not a source change.
report_bytes = subprocess.check_output(["git", "show", "HEAD:experiments/gamepad_input/evidence/GP-HW-001.md"], cwd=root)
if (record.get("status") != "SA_APPROVED_WITH_DOCUMENTARY_EXCEPTION"
        or record.get("report_sha256") != hashlib.sha256(report_bytes).hexdigest()
        or not record.get("sa_review_url")
        or record.get("scope") != "TASK-002 USB-only diagnostic bench"):
    raise RuntimeError("G0 BLOCKED: missing or mismatched SA admission")
# Admission must be tracked; the file is a procedural evidence guard, not authentication.
subprocess.check_call(["git", "ls-files", "--error-unmatch", "evidence/g0_admission.json", "include/verified_map.h"], cwd=root)
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "."], cwd=root, text=True).strip()
if dirty:
    raise RuntimeError("Commit scoped changes before target build; keep local_config.h ignored")
env.Append(CPPDEFINES=[("GP_BUILD_SHA", env.StringifyMacro(sha))])
