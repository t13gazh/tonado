import io
import wave

from core.services import address_announcer as announcer


def test_address_is_spelled_digit_by_digit() -> None:
    assert announcer.address_clips("10.0.1.25") == [
        "intro", "1", "0", "dot", "0", "dot", "1", "dot", "2", "5", "outro",
    ]


def test_every_clip_exists_and_joins_into_one_wav() -> None:
    clips = announcer.address_clips("123.45.67.89") + ["0", "failed"]
    with wave.open(io.BytesIO(announcer.build_wav(clips))) as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getnframes() > wav.getframerate() * 5
