import copy
from pydub import AudioSegment


def delete_range(audio: AudioSegment, start_ms: int, end_ms: int) -> AudioSegment:
    start_ms = max(0, start_ms)
    end_ms = min(len(audio), end_ms)
    if start_ms >= end_ms:
        return audio
    return audio[:start_ms] + audio[end_ms:]


def silence_range(audio: AudioSegment, start_ms: int, end_ms: int) -> AudioSegment:
    start_ms = max(0, start_ms)
    end_ms = min(len(audio), end_ms)
    if start_ms >= end_ms:
        return audio
    silence = AudioSegment.silent(
        duration=end_ms - start_ms,
        frame_rate=audio.frame_rate,
    )
    return audio[:start_ms] + silence + audio[end_ms:]


def delete_point(audio: AudioSegment, position_ms: int) -> AudioSegment:
    position_ms = max(0, min(len(audio), position_ms))
    chunk_ms = 1
    return audio[:position_ms] + audio[position_ms + chunk_ms :]


def insert(audio: AudioSegment, position_ms: int, insert_audio: AudioSegment) -> AudioSegment:
    position_ms = max(0, min(len(audio), position_ms))
    return audio[:position_ms] + insert_audio + audio[position_ms:]


def copy_range(audio: AudioSegment, start_ms: int, end_ms: int) -> AudioSegment:
    start_ms = max(0, start_ms)
    end_ms = min(len(audio), end_ms)
    if start_ms >= end_ms:
        return AudioSegment.empty()
    return audio[start_ms:end_ms]


def paste(audio: AudioSegment, position_ms: int, clip: AudioSegment) -> AudioSegment:
    return insert(audio, position_ms, clip)


def move(audio: AudioSegment, src_start_ms: int, src_end_ms: int, dest_ms: int) -> AudioSegment:
    src_start_ms = max(0, src_start_ms)
    src_end_ms = min(len(audio), src_end_ms)
    if src_start_ms >= src_end_ms:
        return audio
    clip = audio[src_start_ms:src_end_ms]
    without = audio[:src_start_ms] + audio[src_end_ms:]
    dest_ms = max(0, min(len(without), dest_ms))
    return without[:dest_ms] + clip + without[dest_ms:]


def fade_in(audio: AudioSegment, duration_ms: int, start_ms: int | None = None) -> AudioSegment:
    if duration_ms <= 0:
        return audio
    if start_ms is not None and start_ms > 0:
        before = audio[:start_ms]
        segment = audio[start_ms : start_ms + duration_ms]
        after = audio[start_ms + duration_ms :]
        faded = segment.fade_in(duration_ms)
        return before + faded + after
    duration_ms = min(duration_ms, len(audio))
    return audio.fade_in(duration_ms)


def fade_out(audio: AudioSegment, duration_ms: int, end_ms: int | None = None) -> AudioSegment:
    if duration_ms <= 0:
        return audio
    if end_ms is not None and end_ms < len(audio):
        start_ms = max(0, end_ms - duration_ms)
        before = audio[:start_ms]
        segment = audio[start_ms:end_ms]
        after = audio[end_ms:]
        faded = segment.fade_out(duration_ms)
        return before + faded + after
    duration_ms = min(duration_ms, len(audio))
    return audio.fade_out(duration_ms)


def volume(audio: AudioSegment, gain_db: float, start_ms: int | None = None, end_ms: int | None = None) -> AudioSegment:
    if start_ms is None and end_ms is None:
        return audio + gain_db
    start_ms = max(0, start_ms or 0)
    end_ms = min(len(audio), end_ms or len(audio))
    if start_ms >= end_ms:
        return audio
    before = audio[:start_ms]
    segment = audio[start_ms:end_ms]
    after = audio[end_ms:]
    adjusted = segment + gain_db
    return before + adjusted + after


OPERATIONS = {
    "delete_range": lambda audio, p: delete_range(audio, p["start_ms"], p["end_ms"]),
    "silence_range": lambda audio, p: silence_range(audio, p["start_ms"], p["end_ms"]),
    "delete_point": lambda audio, p: delete_point(audio, p["position_ms"]),
    "insert": lambda audio, p: insert(audio, p["position_ms"], p["clip_audio"]),
    "copy": lambda audio, p: copy_range(audio, p["start_ms"], p["end_ms"]),
    "paste": lambda audio, p: paste(audio, p["position_ms"], p["clip_audio"]),
    "move": lambda audio, p: move(audio, p["src_start_ms"], p["src_end_ms"], p["dest_ms"]),
    "fade_in": lambda audio, p: fade_in(audio, p["duration_ms"], p.get("start_ms")),
    "fade_out": lambda audio, p: fade_out(audio, p["duration_ms"], p.get("end_ms")),
    "volume": lambda audio, p: volume(audio, p["gain_db"], p.get("start_ms"), p.get("end_ms")),
}
