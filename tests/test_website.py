"""Tests for serving the built website from the API."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.website import add_website


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("picks page")
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "index.html").write_text("results page")
    (tmp_path / "results" / "__next.results").mkdir()
    (tmp_path / "results" / "__next.results" / "__PAGE__.txt").write_text("page data")
    (tmp_path / "_next").mkdir()
    (tmp_path / "_next" / "app.js").write_text("code")
    app = FastAPI()

    @app.post("/v1/example")
    def example() -> str:
        return "ok"

    add_website(app, tmp_path)
    return TestClient(app)


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("/", "picks page"),
        ("/results/", "results page"),
        ("/results", "results page"),
        ("/_next/app.js", "code"),
        ("/results/__next.results.__PAGE__.txt", "page data"),
    ],
)
def test_pages_are_served(client, path, text):
    response = client.get(path)

    assert (response.status_code, response.text) == (200, text)


def test_browsers_can_ask_if_a_page_exists(client):
    assert client.head("/").status_code == 200


def test_api_errors_are_not_replaced_by_the_website(client):
    assert client.get("/v1/example").status_code == 405
    assert client.get("/nothing-here").status_code == 404


def test_api_works_without_a_built_website(tmp_path):
    app = FastAPI()
    add_website(app, tmp_path / "missing")

    assert TestClient(app).get("/").status_code == 404
    assert TestClient(app).get("/openapi.json").status_code == 200
