# Ownership and extension boundaries

This package owns HTTP execution, bounded transient retries, error translation,
JSON decoding and v1/v2 voice-list traversal. It never reads environment variables,
credentials files, user projects, audio files, or UI state. API keys arrive as
explicit arguments. Errors never include raw provider response bodies or request secrets; they carry at most
a short single-line reason taken from a JSON error body, with every request header value masked.

Applications retain model selection, voice dataclasses and caching, payloads,
output format, audio timing, PCM/WAV conversion, screenplay parsing, manifests,
job resume policy, creative direction and UI behavior. The two applications are
not merged.

`opener` and `sleep` are explicit extension points. The worked offline example
injects a context-managed response and a sleeper; tests use them to exercise retry
and pagination failures without paid API calls. An opener must accept a urllib
Request and `timeout`, and return a context manager with `read()` and `headers`.
A sleeper accepts seconds. Normal callers omit both.

The public API is re-exported from `elevenlabs_transport`; consumers should not
import private names. Python >=3.9, no runtime dependencies. This package is typed.
The formatter's lib boundary expressly allows this framework-free package.
