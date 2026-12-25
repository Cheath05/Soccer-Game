"""The backend's tests, shared between this machine and a second one if there is one.

    python3 scripts/share_tests.py [unit|integration|all] [--local]

Every test file is a job, and a slow unit test file is several. Each machine takes the next one, the
longest first, whenever it has a core free. What compares golden values stays here, and so does what
needs the real player data (data/worlds) unless the second machine has a copy. This never copies it:
only tracked code, data/config and the patch notes go over. Put it there by hand, and only on a
machine of your own.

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
WORLDS_THERE = 5  # tests with the real world that run there at once: each takes about 0.5 GB
WORLD = "data/worlds/base-2026-27.sqlite"
PYTEST = ["-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider"]
NO_LINK = 255  # ssh's own exit code
PART = 25.0  # s: a unit test file that takes longer is split into parts of about this


def copy_code() -> bool:
    if not (SETTINGS / "ssh_config").exists():
        return False
    files = subprocess.run(
        ["git", "ls-files", "backend", "data/config", "data/changelog.yaml",
         "data/import_profiles", "frontend/src/lib"],
        cwd=ROOT, capture_output=True, check=True).stdout
    done = subprocess.run(
        ["rsync", "-a", "--files-from=-", "-e", " ".join(SSH[:-1]), "./", f"second:{THERE}/"],
        cwd=ROOT, input=files, capture_output=True)
    return done.returncode == 0


def has_world() -> bool:
    """Whether the second machine has the real player data."""
    return subprocess.run([*SSH, f"test -f {THERE}/{WORLD}"], capture_output=True).returncode == 0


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
    """What's still to run, longest first: only here, with the real world, or anywhere."""

    def __init__(self, files: list[Path], times: dict[str, float]) -> None:
        self.here: list[str] = []
        self.world: list[str] = []
        self.either: list[str] = []
        jobs = [(seconds, job, f.read_text())
                for f in files for job, seconds in parts(f, times).items()]
        for _, job, source in sorted(jobs, reverse=True):
            (self.here if "GOLDEN" in source else self.world if "worlds" in source
             else self.either).append(job)
        self.lock = threading.Lock()
        self.results: dict[str, tuple[str, int, float, str]] = {}

    def __len__(self) -> int:
        return len(self.here) + len(self.world) + len(self.either)

    def take(self, where: str) -> str | None:
        """The next job for "here", "there", or "there, world": a slot for those first."""
        with self.lock:
            queues = {"here": (self.here, self.world, self.either), "there": (self.either,),
                      "there, world": (self.world, self.either)}[where]
            return next((queue.pop(0) for queue in queues if queue), None)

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
        jobs.results[name] = (where.split(",")[0], done.returncode, time.monotonic() - start,
                              done.stdout + done.stderr)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    kinds = ["unit", "integration"] if not args or args[0] == "all" else [args[0]]
    times_file = SETTINGS / "test_times.json"
    times = json.loads(times_file.read_text()) if times_file.exists() else {}
    jobs = Jobs([f for k in kinds for f in (BACKEND / "tests" / k).glob("test_*.py")], times)
    total = len(jobs)
    both = "--local" not in sys.argv and copy_code()
    print("Two machines." if both else "This machine only.", f"{total} jobs.", flush=True)
    start = time.monotonic()
    worlds = WORLDS_THERE if both and has_world() else 0
    # Whole seasons fill its memory before they fill its cores.
    slots = WORLDS_THERE + 3 if worlds and "integration" in kinds else SLOTS["there"]
    there = [threading.Thread(target=work, args=(jobs, "there, world" if k < worlds else "there"))
             for k in range(slots if both else 0)]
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
