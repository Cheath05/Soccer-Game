"""The backend's tests, shared between this machine and a second one if there is one.

    python3 scripts/share_tests.py [unit|integration|all] [--local]

Every test file is a job, and a slow unit test file is several. Each machine takes the next one, the
longest first, whenever it has a core free. What needs the real player data (data/worlds) or this
machine's golden values stays here: only tracked code, data/config and the patch notes are ever
copied over.

The second machine is ``Host second`` in ~/.config/footsim/ssh_config, with a virtual environment in
~/footsim-tests/game/backend/.venv. Without it, or if it can't be reached, everything runs here.
"""

import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
SETTINGS = Path.home() / ".config" / "footsim"
SSH = ["ssh", "-F", str(SETTINGS / "ssh_config"), "second"]
THERE = "footsim-tests/game"
SLOTS = {"here": 8, "there": 14}
ONLY_HERE = ("worlds", "GOLDEN")  # in a test's source: it needs the world, or golden values
PYTEST = ["-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider"]
NO_LINK = 255  # ssh's own exit code
PART = 25.0  # s: a unit test file that takes longer is split into parts of about this


def copy_code() -> bool:
    if not (SETTINGS / "ssh_config").exists():
        return False
    files = subprocess.run(
        ["git", "ls-files", "backend", "data/config", "data/changelog.yaml"],
        cwd=ROOT, capture_output=True, check=True).stdout
    done = subprocess.run(
        ["rsync", "-a", "--files-from=-", "-e", " ".join(SSH[:-1]), "./", f"second:{THERE}/"],
        cwd=ROOT, input=files, capture_output=True)
    return done.returncode == 0


def parts(file: Path, times: dict[str, float]) -> dict[str, float]:
    """The jobs ``file`` makes, as pytest arguments, and about how long each takes. Integration
    files stay whole: their tests share a season played once."""
    name = str(file.relative_to(BACKEND))
    seconds = times.get(name, 20.0)
    tests = re.findall(r"^def (test_\w+)", file.read_text(), re.M)
    n = 1 if "integration" in name else min(math.ceil(seconds / PART), len(tests))
    if n <= 1:
        return {name: seconds}
    return {" ".join(f"{name}::{test}" for test in tests[k::n]): seconds / n for k in range(n)}


class Jobs:
    """What's still to run, longest first."""

    def __init__(self, files: list[Path], times: dict[str, float]) -> None:
        self.here: list[str] = []
        self.either: list[str] = []
        jobs = [(seconds, job, any(w in f.read_text() for w in ONLY_HERE))
                for f in files for job, seconds in parts(f, times).items()]
        for _, job, here in sorted(jobs, reverse=True):
            (self.here if here else self.either).append(job)
        self.lock = threading.Lock()
        self.results: dict[str, tuple[str, int, float, str]] = {}

    def take(self, where: str) -> str | None:
        with self.lock:
            if where == "here" and self.here:
                return self.here.pop(0)
            return self.either.pop(0) if self.either else None

    def give_back(self, name: str) -> None:
        with self.lock:
            self.here.append(name)


def work(jobs: Jobs, where: str) -> None:
    while (name := jobs.take(where)) is not None:
        start = time.monotonic()
        if where == "here":
            done = subprocess.run([".venv/bin/python", *PYTEST, *name.split()], cwd=BACKEND,
                                  capture_output=True, text=True)
        else:
            done = subprocess.run(
                [*SSH, f"cd {THERE}/backend && OPENBLAS_NUM_THREADS=1 .venv/bin/python "
                       f"{' '.join(PYTEST)} {name}"], capture_output=True, text=True)
            if done.returncode == NO_LINK:
                jobs.give_back(name)
                return
        jobs.results[name] = (where, done.returncode, time.monotonic() - start,
                              done.stdout + done.stderr)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    kinds = ["unit", "integration"] if not args or args[0] == "all" else [args[0]]
    times_file = SETTINGS / "test_times.json"
    times = json.loads(times_file.read_text()) if times_file.exists() else {}
    jobs = Jobs([f for k in kinds for f in (BACKEND / "tests" / k).glob("test_*.py")], times)
    total = len(jobs.here) + len(jobs.either)
    both = "--local" not in sys.argv and copy_code()
    print("Two machines." if both else "This machine only.", f"{total} jobs.", flush=True)
    start = time.monotonic()
    there = [threading.Thread(target=work, args=(jobs, "there"))
             for _ in range(SLOTS["there"] if both else 0)]
    here = [threading.Thread(target=work, args=(jobs, "here")) for _ in range(SLOTS["here"])]
    for t in there + here:
        t.start()
    for t in there + here:
        t.join()
    work(jobs, "here")  # whatever the second machine gave back after everybody here had finished
    failed = {n: r for n, r in jobs.results.items() if r[1] != 0}
    for name, (where, code, _, output) in sorted(failed.items()):
        print(f"\nFAILED ({where}, exit {code}): {name}\n{output[-3000:]}")
    for where in SLOTS:
        ran = [r for r in jobs.results.values() if r[0] == where]
        print(f"{where}: {len(ran)} jobs, {sum(r[2] for r in ran):.0f} s of work")
    print(f"{total - len(failed)} of {total} jobs passed in {time.monotonic() - start:.0f} s")
    if SETTINGS.exists():
        took: dict[str, float] = {}
        for name, result in jobs.results.items():
            file = name.split("::")[0]
            took[file] = round(took.get(file, 0.0) + result[2], 1)
        times |= took
        times_file.write_text(json.dumps(times, indent=0, sort_keys=True))
    return 1 if failed or len(jobs.results) != total else 0


if __name__ == "__main__":
    os.nice(5)
    sys.exit(main())
