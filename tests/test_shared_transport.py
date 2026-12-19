import json
from unittest.mock import patch

import pytest
from elevenlabs_transport import RequestError

from lib.config import ElevenLabsConfig
from lib.elevenlabs.client import ElevenLabsClient, NonRetryableError
from lib.models import VoiceSettings


def client():
    return ElevenLabsClient(ElevenLabsConfig("test", "https://example.invalid", 12))


def test_payload_format_bytes_and_rate_limit_survive_adapter():
    with patch(
        "lib.elevenlabs.client.request_bytes",
        return_value=(b"audio", {"x-rate-limit-remaining": "5"}),
    ) as request:
        result = client().generate_audio(
            voice_id="voice",
            text="hello",
            model_id="model",
            output_format="mp3_44100_128",
            voice_settings=VoiceSettings(0.5, 0.75, 0, 1),
        )
    assert result == (b"audio", 5)
    assert json.loads(request.call_args.kwargs["body"])["output_format"] == "mp3_44100_128"
    assert request.call_args.kwargs["headers"]["Accept"] == "audio/mpeg"
    assert request.call_args.kwargs["max_retries"] == 2
    assert request.call_args.kwargs["timeout"] == 12


def test_auth_failure_and_optional_alignment_contracts():
    with patch("lib.elevenlabs.client.request_bytes", side_effect=RequestError("rejected", 401)):
        with pytest.raises(NonRetryableError):
            client().generate_audio(
                voice_id="voice",
                text="hello",
                model_id="model",
                output_format="mp3_44100_128",
                voice_settings=VoiceSettings(0.5, 0.75, 0, 1),
            )
        assert client().fetch_alignment(voice_id="voice", text="hello", model_id="model") is None


def test_voice_record_mapping_remains_local():
    with patch(
        "lib.elevenlabs.client.list_voice_records",
        return_value=[{"voice_id": "a", "name": "A"}, {"voice_id": "missing-name"}],
    ) as listing:
        result = client().list_voices()
    assert len(result) == 1
    assert result[0].voice_id == "a"
    assert result[0].labels is None
    assert "paginated" not in listing.call_args.kwargs
