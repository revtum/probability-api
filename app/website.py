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
    app.add_api_route("/", _sender(folder / "index.html"), include_in_schema=False)
    for item in folder.iterdir():
        if item.is_dir():
            app.mount(f"/{item.name}", StaticFiles(directory=item, html=True))
        else:
            app.add_api_route(f"/{item.name}", _sender(item), include_in_schema=False)


def _sender(path: Path):
    def send() -> FileResponse:
        return FileResponse(path)

    return send
