# ElevenLabs transport

Shared synchronous HTTP transport and voice discovery for `audio-house` and
`elevenlabs-screenplay-formatter`. It uses only Python's standard library.

From this directory:

```sh
python3 -m pip install -e .
python3 examples/offline_transport.py
python3 -m unittest discover -s tests -v
```

The example uses an injected response; it needs no API key and makes no network
requests. Public API: `request_bytes`, `request_json`, `list_voice_records`, and
`RequestError`.

```python
from elevenlabs_transport import request_bytes

# Credentials, URLs, payloads and audio formats are chosen by the application.
audio, headers = request_bytes(
    "POST", url, headers={"xi-api-key": api_key}, body=payload,
    timeout=120, max_retries=3,
)
```

`max_retries` counts additional attempts (0–8). Authentication and validation
failures are immediate; only network errors and HTTP 408/429/500/502/503/504 retry.
Retries apply to one HTTP call. They do not resume jobs or guarantee that a
provider did not process a request whose response was lost. Header names are
lowercase. Bytes are never decoded or converted by `request_bytes`.

Consumers depend on a git tag, not a sibling checkout:

```toml
dependencies = ["elevenlabs-transport @ git+https://github.com/ryan258/components.git@elevenlabs-transport-v0.1.0#subdirectory=elevenlabs_transport"]
```

To work on the package and a consumer together, point the consumer at a local checkout with
`uv pip install -e ../components/elevenlabs_transport` (or a temporary `[tool.uv.sources]` path entry). See [boundaries](docs/architecture.md).
