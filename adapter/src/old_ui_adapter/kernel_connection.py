import asyncio
import json
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Never

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake
from websockets.frames import CloseCode

from old_ui_adapter.messages import (
    FromKernel,
    Outputs,
    Snapshot,
    ToKernel,
    from_kernel,
)
from old_ui_adapter.reports import end, report

SECONDS_BETWEEN_TRIES = 0.5


class KernelConnection:
    def __init__(self, connection: ClientConnection) -> None:
        self._connection = connection
        self._put_aside = deque[FromKernel]()

    async def send(self, message: ToKernel) -> None:
        await self._connection.send(json.dumps(message))

    async def receive(self) -> FromKernel:
        if self._put_aside:
            return self._put_aside.popleft()
        return await self._arriving()

    async def watch(self, node: str) -> Snapshot:
        await self.send({"type": "watch", "node": node})
        while (message := await self._arriving())["type"] != "snapshot":
            self._put_aside.append(message)
        return message

    async def page(self, node: str, before: int) -> Outputs:
        await self.send({"type": "page", "node": node, "before": before})
        while (message := await self._arriving())["type"] != "outputs":
            self._put_aside.append(message)
        return message

    async def _arriving(self) -> FromKernel:
        return from_kernel.validate_json(await self._connection.recv())


async def stay_connected(
    kernel: str, follow: Callable[[KernelConnection], Awaitable[Never]]
) -> Never:
    while True:
        async with await connected(kernel) as connection:
            report(f"Connected to the kernel at {kernel}")
            try:
                await follow(KernelConnection(connection))
            except ConnectionClosed as closed:
                if closed.rcvd and closed.rcvd.code == CloseCode.POLICY_VIOLATION:
                    end(f"The kernel refused the adapter: {closed.rcvd.reason}")
                report("The connection to the kernel is lost")
        await asyncio.sleep(SECONDS_BETWEEN_TRIES)


async def connected(kernel: str) -> ClientConnection:
    address = kernel.replace("http", "ws", 1) + "/ws"
    reported = False
    while True:
        try:
            return await connect(address, proxy=None, max_size=None)
        except (OSError, InvalidHandshake) as error:
            if not reported:
                report(f"The kernel at {kernel} can't be reached yet: {error}")
            reported = True
        await asyncio.sleep(SECONDS_BETWEEN_TRIES)
