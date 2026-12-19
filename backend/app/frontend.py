"""The built React frontend (frontend/dist), served by the same app as the API.

The API knows nothing of React: this module only hands the build's files out. FastAPI
checks them after every API route and the /media mount, so a file in the build never
hides an endpoint. A browser asking for a page that is no file (/przepisy/<slug>/)
gets index.html and React shows the page; a request that asks for no HTML, such as
fetch() to an unknown /api address, still gets 404 as problem details.
"""

from pathlib import Path

from fastapi import FastAPI


def install_frontend(app: FastAPI, directory: Path | None) -> None:
    """Serve the build from directory at /; without a directory the app is the API alone.

    Tests and local work run without a build (the Vite dev server serves the front),
    so None is the normal case there. A directory that is set but missing stops the
    start, so a broken deploy shows at once instead of as empty pages.
    """
    if directory is None:
        return
    app.frontend("/", directory=directory, check_dir=True)
