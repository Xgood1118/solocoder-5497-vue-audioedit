import os
import numpy as np
from pydub import AudioSegment
from scipy.signal import butter, sosfilt
from scipy.io import wavfile


def denoise(audio: AudioSegment, strength: float = 0.5) -> AudioSegment:
    import noisereduce as nr

    samples = np.array(audio.get_array_of_samples(), dtype=np.float64)
    channels = audio.channels
    sample_rate = audio.frame_rate

    if channels > 1:
        samples = samples.reshape((-1, channels)).T
        denoised = []
        for ch in samples:
            denoised_ch = nr.reduce_noise(
                y=ch,
                sr=sample_rate,
                prop_decrease=strength,
                stationary=True,
            )
            denoised.append(denoised_ch)
        result = np.stack(denoised, axis=-1).flatten()
    else:
        result = nr.reduce_noise(
            y=samples,
            sr=sample_rate,
            prop_decrease=strength,
            stationary=True,
        )

    result = np.clip(result, -32768, 32767).astype(np.int16)
    return AudioSegment(
        result.tobytes(),
        frame_rate=sample_rate,
        sample_width=2,
        channels=channels,
    )


def silence_detect(
    audio: AudioSegment,
    threshold_db: float = -40.0,
    min_duration_ms: int = 500,
) -> list:
    chunks = []
    chunk_len = max(10, min_duration_ms // 4)
    n_chunks = len(audio) // chunk_len

    in_silence = False
    silence_start = 0

    for i in range(n_chunks):
        start = i * chunk_len
        end = start + chunk_len
        chunk = audio[start:end]
        dbfs = chunk.dBFS if chunk.dBFS != float("-inf") else -100.0

        if dbfs < threshold_db:
            if not in_silence:
                silence_start = start
                in_silence = True
        else:
            if in_silence:
                duration = start - silence_start
                if duration >= min_duration_ms:
                    chunks.append({
                        "start_ms": silence_start,
                        "end_ms": start,
                        "duration_ms": duration,
                    })
                in_silence = False

    if in_silence:
        duration = len(audio) - silence_start
        if duration >= min_duration_ms:
            chunks.append({
                "start_ms": silence_start,
                "end_ms": len(audio),
                "duration_ms": duration,
            })

    return chunks


def _make_butterworth_sos(low_freq, high_freq, sample_rate, order=4, btype="band"):
    nyq = sample_rate / 2.0
    if btype == "low":
        wn = min(high_freq / nyq, 0.99)
        return butter(order, wn, btype="low", output="sos")
    elif btype == "high":
        wn = max(low_freq / nyq, 0.01)
        return butter(order, wn, btype="high", output="sos")
    else:
        low_wn = max(low_freq / nyq, 0.01)
        high_wn = min(high_freq / nyq, 0.99)
        return butter(order, [low_wn, high_wn], btype="band", output="sos")


def eq(
    audio: AudioSegment,
    low_gain: float = 0.0,
    mid_gain: float = 0.0,
    high_gain: float = 0.0,
) -> AudioSegment:
    sample_rate = audio.frame_rate
    channels = audio.channels
    samples = np.array(audio.get_array_of_samples(), dtype=np.float64)

    if channels > 1:
        samples = samples.reshape((-1, channels))
    else:
        samples = samples.reshape((-1, 1))

    low_band = (20, 300)
    mid_band = (300, 4000)
    high_band = (4000, 20000)

    sos_low = _make_butterworth_sos(*low_band, sample_rate, btype="band")
    sos_mid = _make_butterworth_sos(*mid_band, sample_rate, btype="band")
    sos_high = _make_butterworth_sos(*high_band, sample_rate, btype="band")

    result = np.zeros_like(samples, dtype=np.float64)
    for ch in range(channels):
        ch_data = samples[:, ch]

        low_filtered = sosfilt(sos_low, ch_data)
        mid_filtered = sosfilt(sos_mid, ch_data)
        high_filtered = sosfilt(sos_high, ch_data)

        low_gain_linear = 10.0 ** (low_gain / 20.0)
        mid_gain_linear = 10.0 ** (mid_gain / 20.0)
        high_gain_linear = 10.0 ** (high_gain / 20.0)

        mixed = (
            low_filtered * low_gain_linear
            + mid_filtered * mid_gain_linear
            + high_filtered * high_gain_linear
        )
        result[:, ch] = mixed

    result = np.clip(result.flatten(), -32768, 32767).astype(np.int16)
    return AudioSegment(
        result.tobytes(),
        frame_rate=sample_rate,
        sample_width=2,
        channels=channels,
    )


def compress(
    audio: AudioSegment,
    threshold: float = -20.0,
    ratio: float = 4.0,
    attack: float = 10.0,
    release: float = 100.0,
) -> AudioSegment:
    sample_rate = audio.frame_rate
    channels = audio.channels
    samples = np.array(audio.get_array_of_samples(), dtype=np.float64)

    if channels > 1:
        samples = samples.reshape((-1, channels))
    else:
        samples = samples.reshape((-1, 1))

    peak = np.max(np.abs(samples))
    if peak == 0:
        return audio
    normalized = samples / 32768.0

    threshold_linear = 10.0 ** (threshold / 20.0)
    attack_coeff = np.exp(-1.0 / (sample_rate * attack / 1000.0))
    release_coeff = np.exp(-1.0 / (sample_rate * release / 1000.0))

    envelope = np.zeros_like(normalized)
    env = 0.0
    for i in range(len(normalized)):
        abs_val = np.max(np.abs(normalized[i, :])) if channels > 1 else abs(normalized[i, 0])
        if abs_val > env:
            env = attack_coeff * env + (1 - attack_coeff) * abs_val
        else:
            env = release_coeff * env + (1 - release_coeff) * abs_val
        envelope[i, :] = env

    gain_db = np.zeros_like(envelope)
    above = envelope > threshold_linear
    gain_db[above] = (threshold + (20 * np.log10(envelope[above]) - threshold) / ratio) - 20 * np.log10(
        np.maximum(envelope[above], 1e-10)
    )
    gain_linear = 10.0 ** (gain_db / 20.0)

    result = normalized * gain_linear
    result = np.clip(result.flatten() * 32768.0, -32768, 32767).astype(np.int16)
    return AudioSegment(
        result.tobytes(),
        frame_rate=sample_rate,
        sample_width=2,
        channels=channels,
    )


def lufs_normalize(audio: AudioSegment, target_lufs: float = -14.0) -> AudioSegment:
    sample_rate = audio.frame_rate
    channels = audio.channels
    samples = np.array(audio.get_array_of_samples(), dtype=np.float64)

    if channels > 1:
        samples = samples.reshape((-1, channels))
    else:
        samples = samples.reshape((-1, 1))

    peak = np.max(np.abs(samples))
    if peak == 0:
        return audio
    normalized = samples / 32768.0

    block_size = int(0.4 * sample_rate)
    n_blocks = len(normalized) // block_size

    gating_threshold = -70.0
    relative_threshold = -10.0

    block_loudness = []
    for i in range(n_blocks):
        block = normalized[i * block_size : (i + 1) * block_size]
        rms = np.mean(block**2)
        if rms > 0:
            loudness = 10 * np.log10(rms)
            if loudness > gating_threshold:
                block_loudness.append(loudness)

    if not block_loudness:
        return audio

    gated_blocks = [l for l in block_loudness if l > (sum(block_loudness) / len(block_loudness) + relative_threshold)]
    if not gated_blocks:
        gated_blocks = block_loudness

    integrated_loudness = 10 * np.log10(np.mean([10 ** (l / 10.0) for l in gated_blocks]))

    gain_db = target_lufs - integrated_loudness
    gain_linear = 10.0 ** (gain_db / 20.0)

    result = np.clip(normalized * gain_linear * 32768.0, -32768, 32767).astype(np.int16)
    return AudioSegment(
        result.tobytes(),
        frame_rate=sample_rate,
        sample_width=2,
        channels=channels,
    )
