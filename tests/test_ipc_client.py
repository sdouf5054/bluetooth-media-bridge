from __future__ import annotations

import asyncio
import json

import pytest

from app.ipc_client import IPCClient

TITLE = "밤편지"
MESSAGE = (json.dumps({"type": "metadata", "title": TITLE}, ensure_ascii=False) + "\n").encode("utf-8")


class ChunkReader:
    def __init__(self, *chunks: bytes) -> None:
        self._chunks = [*chunks, b""]

    async def read(self, _size: int) -> bytes:
        return self._chunks.pop(0)


def receive(*chunks: bytes) -> list[str]:
    client = IPCClient(auto_reconnect=False)
    titles: list[str] = []
    client.on("metadata", lambda _type, data: titles.append(data["title"]))
    client._reader = ChunkReader(*chunks)
    client._connected = True
    asyncio.run(client._read_loop())
    return titles


@pytest.mark.parametrize("cut", range(1, len(MESSAGE)))
def test_message_split_at_any_byte_is_decoded_intact(cut: int) -> None:
    assert receive(MESSAGE[:cut], MESSAGE[cut:]) == [TITLE]


def test_several_messages_in_one_read() -> None:
    assert receive(MESSAGE * 3) == [TITLE] * 3


def test_invalid_utf8_does_not_drop_the_message() -> None:
    truncated = TITLE.encode("utf-8")[:-1]
    assert receive(b'{"type":"metadata","title":"' + truncated + b'"}\n') == ["밤편\ufffd"]
