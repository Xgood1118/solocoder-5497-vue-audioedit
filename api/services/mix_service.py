import numpy as np
from pydub import AudioSegment


def mix_tracks(tracks: list) -> AudioSegment:
    if not tracks:
        return AudioSegment.empty()

    target_rate = 44100
    target_channels = 2

    processed = []
    for t in tracks:
        audio: AudioSegment = t["audio"]
        start_ms: int = t.get("start_ms", 0)
        volume_db: float = t.get("volume", 0.0)
        muted: bool = t.get("muted", False)

        if muted:
            continue

        audio = audio.set_frame_rate(target_rate)
        audio = audio.set_channels(target_channels)

        if volume_db != 0.0:
            audio = audio + volume_db

        if start_ms > 0:
            silence = AudioSegment.silent(
                duration=start_ms,
                frame_rate=target_rate,
            ).set_channels(target_channels)
            audio = silence + audio

        processed.append(audio)

    if not processed:
        return AudioSegment.silent(duration=0, frame_rate=target_rate).set_channels(target_channels)

    max_len = max(len(a) for a in processed)

    samples_list = []
    for audio in processed:
        samples = np.array(audio.get_array_of_samples(), dtype=np.float64)
        if len(audio) < max_len:
            pad_samples = np.zeros(
                (max_len - len(audio)) * target_channels,
                dtype=np.float64,
            )
            samples = np.concatenate([samples, pad_samples])
        samples_list.append(samples)

    mixed = np.sum(samples_list, axis=0)
    peak = np.max(np.abs(mixed))
    if peak > 32767:
        mixed = mixed * (32767.0 / peak)
    mixed = np.clip(mixed, -32768, 32767).astype(np.int16)

    return AudioSegment(
        mixed.tobytes(),
        frame_rate=target_rate,
        sample_width=2,
        channels=target_channels,
    )
