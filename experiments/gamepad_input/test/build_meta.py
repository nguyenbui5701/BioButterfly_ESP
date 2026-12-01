Import("env")
import subprocess
from pathlib import Path
root = Path(env.subst("$PROJECT_DIR"))
if not (root / "include" / "verified_map.h").is_file():
    raise RuntimeError("G0 BLOCKED: AI-HW GP-HW-001 verified map required before target build")
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "."], cwd=root, text=True).strip()
if dirty:
    raise RuntimeError("Commit scoped changes before target build; keep local_config.h ignored")
env.Append(CPPDEFINES=[("GP_BUILD_SHA", env.StringifyMacro(sha))])
