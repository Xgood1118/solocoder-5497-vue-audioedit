import os
import uuid
import ffmpeg


FORMAT_EXT = {
    "mp3": "mp3",
    "wav": "wav",
    "flac": "flac",
    "m4a": "m4a",
}

FORMAT_CODEC = {
    "mp3": "libmp3lame",
    "wav": "pcm_s16le",
    "flac": "flac",
    "m4a": "aac",
}


def export_audio(
    input_path: str,
    output_dir: str,
    format: str = "mp3",
    bitrate: int = 192,
    sample_rate: int = 44100,
    channels: int = 2,
) -> dict:
    if format not in FORMAT_EXT:
        raise ValueError(f"Unsupported format: {format}. Supported: {list(FORMAT_EXT.keys())}")

    export_id = str(uuid.uuid4())
    ext = FORMAT_EXT[format]
    output_path = os.path.join(output_dir, f"{export_id}.{ext}")

    os.makedirs(output_dir, exist_ok=True)

    try:
        stream = ffmpeg.input(input_path)

        kwargs = {}
        codec = FORMAT_CODEC.get(format)
        if codec:
            kwargs["acodec"] = codec

        if format == "mp3":
            kwargs["audio_bitrate"] = f"{bitrate}k"
        elif format == "m4a":
            kwargs["audio_bitrate"] = f"{bitrate}k"

        stream = ffmpeg.output(
            stream,
            output_path,
            ar=sample_rate,
            ac=channels,
            **kwargs,
        )
        ffmpeg.run(stream, overwrite_output=True, quiet=True)
    except ffmpeg.Error as e:
        if os.path.exists(output_path):
            os.remove(output_path)
        raise RuntimeError(f"FFmpeg export failed: {e.stderr.decode() if e.stderr else str(e)}")

    return {
        "export_id": export_id,
        "format": format,
        "path": output_path,
        "filename": f"{export_id}.{ext}",
    }
