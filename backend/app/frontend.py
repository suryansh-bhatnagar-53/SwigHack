"""Serves the built React app (frontend/dist), so ONE address has both the app and the API
(the Docker image on Render). Local development doesn't use this: Vite serves the app on :5173.

config.FRONTEND_DIST = the dist folder (the Dockerfile sets it); empty = off.
main.py calls page() for "/" and for any GET that matched no route:
- a file that exists in dist (/assets/index-abc.js, /images/biryani.jpg, /favicon.svg) -> that file;
- a missing file (the last part has a dot, e.g. an old /assets/x.js after a redeploy) -> 404,
  never index.html pretending to be JavaScript;
- any other path (/squad, /orders/12, /join/AB12CD) -> index.html; React Router picks the screen.
/api paths never come here: they keep FastAPI's normal JSON errors.
"""
from pathlib import Path

from fastapi.responses import FileResponse, JSONResponse, Response

from . import config


def enabled() -> bool:
    return bool(config.FRONTEND_DIST)


def check_build() -> None:
    """At startup: a FRONTEND_DIST without index.html is a broken image, so say so loudly."""
    if enabled() and not (Path(config.FRONTEND_DIST) / "index.html").is_file():
        raise RuntimeError(f"FRONTEND_DIST={config.FRONTEND_DIST} has no index.html. Run `npm run build` in frontend/.")


def page(path: str) -> Response:
    dist = Path(config.FRONTEND_DIST).resolve()
    wanted = (dist / path.lstrip("/")).resolve()
    # is_relative_to: "/../../etc/passwd" must never leave the dist folder.
    if wanted.is_relative_to(dist) and wanted.is_file():
        return FileResponse(wanted)
    if "." in path.rsplit("/", 1)[-1]:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    # no-cache: after a redeploy the browser asks again and gets the new asset names.
    return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
