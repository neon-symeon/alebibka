"""install_frontend: the React build at / without hiding the API.

Each test builds a small app (health route, problem details, the build) over a fake
build in a temporary folder, so no Node and no real build are needed.
"""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import health
from app.api.problems import install_problem_details
from app.frontend import install_frontend

INDEX = "<!doctype html><title>aleBibka</title><div id=root></div>"
SCRIPT = "console.log('aleBibka')"
HTML = {"Accept": "text/html,application/xhtml+xml"}
JSON = {"Accept": "application/json"}


@pytest.fixture
def build(tmp_path: Path) -> Path:
    """A build like Vite's: index.html and a hashed script in assets/."""
    (tmp_path / "index.html").write_text(INDEX)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-abc123.js").write_text(SCRIPT)
    return tmp_path


def app_with(directory: Path | None) -> TestClient:
    app = FastAPI()
    install_problem_details(app)
    app.include_router(health.router, prefix="/api")
    install_frontend(app, directory)
    return TestClient(app)


def test_home_page_is_index_html(build: Path) -> None:
    response = app_with(build).get("/", headers=HTML)

    assert response.status_code == 200
    assert response.text == INDEX


def test_recipe_address_gets_index_html_for_react(build: Path) -> None:
    response = app_with(build).get("/przepisy/barszcz-czerwony/", headers=HTML)

    assert response.status_code == 200
    assert response.text == INDEX


def test_build_file_is_served(build: Path) -> None:
    response = app_with(build).get("/assets/index-abc123.js")

    assert response.status_code == 200
    assert response.text == SCRIPT
    assert "javascript" in response.headers["content-type"]


def test_missing_build_file_is_404_not_index_html(build: Path) -> None:
    response = app_with(build).get("/assets/gone.js")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_api_route_wins_over_build(build: Path) -> None:
    response = app_with(build).get("/api/health", headers=HTML)

    assert response.json() == {"status": "ok"}


def test_unknown_api_address_from_fetch_is_404_problem(build: Path) -> None:
    response = app_with(build).get("/api/v1/nothing", headers=JSON)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_write_to_a_page_address_is_refused(build: Path) -> None:
    response = app_with(build).post("/przepisy/barszcz-czerwony/", headers=HTML)

    assert response.status_code == 404


def test_without_build_the_app_is_api_alone() -> None:
    client = app_with(None)

    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/", headers=HTML).status_code == 404


def test_missing_build_folder_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="does not exist"):
        app_with(tmp_path / "dist")
