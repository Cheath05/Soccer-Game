"""How long a browser keeps the built pages (api/app.py): the files of a build for good, as their
names change with what's in them, and the page that names them not without asking."""

from pathlib import Path

from fastapi.testclient import TestClient

from footsim.api.app import create_app
from footsim.api.session import CareerSession


def test_the_files_are_kept_and_the_page_is_asked_for(tmp_path: Path) -> None:
    built = tmp_path / "dist"
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text("<p>the game</p>", encoding="utf-8")
    (built / "assets" / "index-abc.js").write_text("1", encoding="utf-8")
    session = CareerSession(tmp_path / "saves", tmp_path / "world.sqlite")
    client = TestClient(create_app(session, frontend=built))
    asset = client.get("/assets/index-abc.js")
    assert asset.status_code == 200 and "immutable" in asset.headers["cache-control"]
    for path in ("/", "/squad"):
        page = client.get(path)
        assert page.text == "<p>the game</p>" and page.headers["cache-control"] == "no-cache"
    missing = client.get("/assets/index-old.js")
    assert missing.status_code == 404 and "cache-control" not in missing.headers
