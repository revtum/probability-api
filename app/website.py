"""Serves the built website in frontend/out next to the API."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

WEBSITE_PATH = Path(__file__).parent.parent / "frontend" / "out"


def add_website(app: FastAPI, folder: Path = WEBSITE_PATH) -> None:
    """Add each page's address. Does nothing if the website hasn't been built.

    Pages are added one by one, because sharing everything at "/" would also catch
    mistyped API addresses and change their errors.
    """
    if not (folder / "index.html").is_file():
        return
    _add_file(app, "/", folder / "index.html")
    for item in folder.iterdir():
        if item.is_dir():
            _add_page_data(app, item)
            app.mount(f"/{item.name}", StaticFiles(directory=item, html=True))
        else:
            _add_file(app, f"/{item.name}", item)


def _add_page_data(app: FastAPI, page: Path) -> None:
    """Next.js asks for "__next.players.__PAGE__.txt" to change pages without reloading,
    but on Windows it saves that file as "__next.players/__PAGE__.txt"."""
    for file in page.glob("__next.*/**/*.txt"):
        name = ".".join(file.relative_to(page).parts)
        _add_file(app, f"/{page.name}/{name}", file)


def _add_file(app: FastAPI, address: str, path: Path) -> None:
    app.add_api_route(
        address, _sender(path), methods=["GET", "HEAD"], include_in_schema=False
    )


def _sender(path: Path):
    def send() -> FileResponse:
        return FileResponse(path)

    return send
