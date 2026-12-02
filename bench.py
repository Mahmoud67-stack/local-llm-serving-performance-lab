"""Measure inference on a loopback OpenAI-compatible server."""

import argparse
import http.client
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from urllib.parse import urlsplit

from protocol import MAX_EVENT_BYTES, events


def endpoint(url):
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or parts.hostname not in {"127.0.0.1", "::1"}
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("endpoint must be an explicit HTTP(S) loopback address")
    return parts


def measure(url, model, stream):
    parts = endpoint(url)
    factory = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    connection = factory(parts.hostname, parts.port, timeout=15)
    started = time.perf_counter()
    first = None
    chunks = 0
    try:
        body = {
            "model": model,
            "messages": [{"role": "user", "content": "List three colors."}],
            "stream": stream,
            "max_tokens": 32,
        }
        connection.request(
            "POST",
            parts.path or "/v1/chat/completions",
            json.dumps(body),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        if stream:

            def bounded_lines():
                remaining = MAX_EVENT_BYTES
                while line := response.readline(MAX_EVENT_BYTES + 1):
                    remaining -= len(line)
                    if remaining < 0:
                        raise ValueError("stream exceeded byte budget")
                    if time.perf_counter() - started > 30:
                        raise TimeoutError("stream exceeded time budget")
                    yield line

            for item in events(bounded_lines()):
                if any(
                    choice.get("delta", {}).get("content") for choice in item.get("choices", [])
                ):
                    chunks += 1
                    if first is None:
                        first = time.perf_counter() - started
            if first is None:
                raise ValueError("stream produced no text")
        else:
            raw = response.read(MAX_EVENT_BYTES + 1)
            if len(raw) > MAX_EVENT_BYTES:
                raise ValueError("response exceeded the byte limit")
            if not json.loads(raw)["choices"][0]["message"]["content"]:
                raise ValueError("response produced no text")
        return {
            "seconds": time.perf_counter() - started,
            "first_text_seconds": first,
            "text_chunks": chunks,
        }
    finally:
        connection.close()


def percentile95(samples):
    values = sorted(samples)
    return values[math.ceil(0.95 * len(values)) - 1] if values else None


def run(url, model, *, stream, concurrency, count):
    endpoint(url)
    if not 1 <= concurrency <= 16 or not 1 <= count <= 200:
        raise ValueError("supported limits are 16 concurrent requests and 200 total")

    def record(_):
        try:
            return measure(url, model, stream)
        except (
            OSError,
            ValueError,
            http.client.HTTPException,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
        ) as e:
            return {"error": type(e).__name__}

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(record, range(count)))
    elapsed = time.perf_counter() - started
    good = [row for row in results if "error" not in row]
    full = [row["seconds"] for row in good]
    first = [row["first_text_seconds"] for row in good if row["first_text_seconds"] is not None]
    return {
        "stream": stream,
        "concurrency": concurrency,
        "requests": count,
        "failures": count - len(good),
        "successful_requests_per_second": len(good) / elapsed if elapsed else None,
        "median_seconds": median(full) if full else None,
        "p95_seconds": percentile95(full),
        "p95_first_text_seconds": percentile95(first),
        "samples": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--fixture", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--count", type=int, default=12)
    args = parser.parse_args()
    if not args.fixture and not args.model:
        parser.error("--model is required with --url")

    def workload(url, model):
        return [
            run(url, model, stream=stream, concurrency=concurrency, count=args.count)
            for stream in (False, True)
            for concurrency in (1, 2, 4)
        ]

    if args.fixture:
        from fixture import serve

        with serve() as url:
            report = workload(url, "deterministic-fixture")
    else:
        report = workload(args.url, args.model)
    label = "synthetic_fixture" if args.fixture else "operator_endpoint"
    print(json.dumps({"source": label, "workloads": report}, indent=2, allow_nan=False))
    return 1 if any(row["failures"] for row in report) else 0


if __name__ == "__main__":
    raise SystemExit(main())
