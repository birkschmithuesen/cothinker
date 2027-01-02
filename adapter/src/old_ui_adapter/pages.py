from collections.abc import Generator
from contextlib import aclosing, contextmanager
from pathlib import Path
from socket import socket
from typing import override

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

PAGES = {"meet-dev": "meet_dev", "chat": "meeting_chat", "room": "room_display"}
OWN_TEXTS = Path(__file__).parent / "texts"


class PassOn:
    def __init__(self, old_server: str) -> None:
        self._old_server = old_server
        self._transport = httpx.AsyncHTTPTransport(
            limits=httpx.Limits(max_keepalive_connections=0)
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        passed_on = httpx.Request(
            request.method,
            self._old_server + request.url.path,
            headers=request.headers.raw,
            content=await request.body(),
        )
        answer = await self._transport.handle_async_request(passed_on)
        async with aclosing(answer):
            response = StreamingResponse(answer.aiter_raw(), answer.status_code)
            response.raw_headers = answer.headers.raw
            await response(scope, receive, send)


class PageServer(uvicorn.Server):
    @override
    @contextmanager
    def capture_signals(self) -> Generator[None]:
        yield


def page_files(folder: Path) -> StaticFiles:
    return StaticFiles(directory=folder, html=True, follow_symlink=True)


def own_texts(page: str) -> Route:
    async def answer(_: Request) -> FileResponse:
        return FileResponse(
            OWN_TEXTS / f"{page}.js", headers={"Cache-Control": "no-cache"}
        )

    return Route(f"/{page}/texts.js", answer)


async def serve_pages(listener: socket, old_server: str, old_repository: Path) -> None:
    surfaces = old_repository / "surfaces"
    pass_on = PassOn(old_server)
    app = Starlette(
        routes=[
            Route("/snapshot", pass_on),
            Route("/events", pass_on),
            Route("/actions", pass_on),
            *(own_texts(page) for page in PAGES),
            *(
                Mount(f"/{page}", page_files(surfaces / folder))
                for page, folder in PAGES.items()
            ),
        ]
    )
    config = uvicorn.Config(
        app, date_header=False, server_header=False, log_level="warning", ws="none"
    )
    await PageServer(config).serve(sockets=[listener])
