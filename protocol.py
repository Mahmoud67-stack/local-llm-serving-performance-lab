"""Parse bounded server-sent events from an OpenAI-compatible local endpoint."""

import json
from collections.abc import Iterable, Iterator

MAX_EVENT_BYTES = 1_000_000


def events(lines: Iterable[bytes]) -> Iterator[dict]:
    data: list[bytes] = []
    size = 0
    for line in lines:
        if len(line) > MAX_EVENT_BYTES:
            raise ValueError("event line exceeds the size limit")
        line = line.rstrip(b"\r\n")
        if not line:
            if data:
                payload = b"\n".join(data)
                if payload == b"[DONE]":
                    return
                item = json.loads(payload)
                if not isinstance(item, dict):
                    raise ValueError("expected an event object")
                yield item
                data.clear()
                size = 0
            continue
        if line.startswith(b"data:"):
            value = line[5:].removeprefix(b" ")
            size += len(value) + 1
            if size > MAX_EVENT_BYTES:
                raise ValueError("event exceeds the size limit")
            data.append(value)
    if data:
        raise ValueError("unterminated server-sent event")
