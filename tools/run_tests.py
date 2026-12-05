"""Run the regression suite from this checkout with isolated default preferences."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


def main():
    args = sys.argv[1:]
    isolate = "--isolate-modules" in args
    if isolate:
        args.remove("--isolate-modules")
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "src"), env.get("PYTHONPATH"))))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    with TemporaryDirectory(prefix="orcaview-tests-") as temp:
        env.setdefault("ORCAVIEW_CONFIG_DIR", temp)
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", *args]
        if not isolate:
            return subprocess.run(command, env=env, cwd=ROOT).returncode
        # An unattended native dialog in one module must not hide the results of the rest.
        failed = []
        for path in sorted((ROOT / "tests").glob("test*.py")):
            try:
                subprocess.run([*command, "-p", path.name], env=env, cwd=ROOT, timeout=120, check=True)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
                print(f"{path.name}: {exc}", file=sys.stderr, flush=True)
                failed.append(path.name)
        if failed:
            print("Failed modules: " + ", ".join(failed), file=sys.stderr)
        return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
