"""Refuses request bodies that are too big, before they are parsed.

The schemas limit each field, but only after the whole body has been read into memory. This
stops reading at the limit, so a huge request can't use up the server's memory.
"""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

KB = 1024
DEFAULT_LIMIT = 512 * KB  # enough for 64 KB of code, even if every character is escaped
ADMIN_LIMIT = 16 * KB * KB  # test cases can be large


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        limit = ADMIN_LIMIT if scope["path"].startswith("/admin/") else DEFAULT_LIMIT
        # Count what really arrives. The Content-Length header can be missing or wrong.
        chunks: list[Message] = []
        size = 0
        while True:
            message = await receive()
            chunks.append(message)
            size += len(message.get("body", b""))
            if size > limit:
                await JSONResponse({"detail": "The request is too big"}, 413)(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        # Hand the app what was read, then let it listen for a disconnect as usual.
        waiting = iter(chunks)

        async def replay() -> Message:
            return next(waiting, None) or await receive()

        await self._app(scope, replay, send)
