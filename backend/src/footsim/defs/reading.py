"""Reading the game's YAML, which every start of the game waits for.

With libyaml (computers) it's read by that. The phone has only PyYAML's own parser, a good deal
slower: ios/scripts/assemble_bundle.sh runs this module over the bundle's ``data``, which leaves
what each file says beside them, already read (as compileall does for the code), and here it is
found by the file's own contents, so a changed file is simply read again."""

import pickle
import sys
from functools import cache
from hashlib import blake2b
from pathlib import Path
from typing import Any

import yaml

from footsim.core.paths import REPO_ROOT

ALREADY = REPO_ROOT / "data" / "already-read.pickle"  # only in the apps
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _name(data: bytes) -> bytes:
    return blake2b(data, digest_size=16).digest()


@cache
def _already(path: Path) -> dict[bytes, bytes]:
    found: dict[bytes, bytes] = pickle.loads(path.read_bytes()) if path.exists() else {}
    return found


def read_yaml(path: Path) -> Any:
    """What ``path`` says, as plain data (the caller's own)."""
    data = path.read_bytes()
    known = _already(ALREADY).get(_name(data))
    if known is not None:
        return pickle.loads(known)
    return yaml.load(data.decode("utf-8"), Loader=_LOADER)  # noqa: S506 - a safe loader


def read_ahead(root: Path) -> int:
    """Read every YAML file under ``root`` now, for the game to find. How many there were."""
    files = sorted(root.rglob("*.yaml"))
    read = {_name(f.read_bytes()): pickle.dumps(read_yaml(f)) for f in files}
    (root / ALREADY.name).write_bytes(pickle.dumps(read))
    return len(files)


if __name__ == "__main__":
    print(f"read ahead: {read_ahead(Path(sys.argv[1]))} files")
