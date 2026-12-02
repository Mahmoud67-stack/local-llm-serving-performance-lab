# Local LLM Serving Performance Lab

Compare streaming and non-streaming inference at concurrency levels 1, 2 and 4.
The harness runs a fixed bounded prompt on an explicit loopback OpenAI-compatible endpoint.

```powershell
python -m unittest -v
python bench.py --fixture --count 8
python bench.py --url http://127.0.0.1:8000/v1/chat/completions --model LOCAL_MODEL --count 12
```

Reports include median and nearest-rank p95 end-to-end latency, successful requests per second,
and failures. First streamed text approximates time to first token. Some providers batch
several tokens into one chunk, so the harness also reports chunk count separately. Non-streaming
requests have no first-text measurement. Warmup, prompts, model versions, and hardware can change
results. The fixture verifies client behavior and produces no model-performance claims.

The benchmark sends no credentials and refuses remote addresses. Individual reads time out after
15 seconds of socket inactivity. Streaming responses have byte limits and an elapsed-time check
between lines. The benchmark reports a nonzero exit code if any workload records a failure.
