import os
import uuid
import shutil
import numpy as np

from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
from pydub import AudioSegment

from services import edit_service, process_service, mix_service, export_service, batch_service

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")

ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "flac"}
CHUNK_SIZE = 1024 * 1024

file_registry: dict = {}
undo_stacks: dict = {}
redo_stacks: dict = {}
clipboard: dict = {}


def _ensure_dirs():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _get_file_dir(file_id: str) -> str:
    return os.path.join(UPLOAD_DIR, file_id)


def _get_original_path(file_id: str) -> str | None:
    fdir = _get_file_dir(file_id)
    if not os.path.isdir(fdir):
        return None
    for f in os.listdir(fdir):
        if f.startswith("original."):
            return os.path.join(fdir, f)
    return None


def _get_current_path(file_id: str) -> str | None:
    fdir = _get_file_dir(file_id)
    if not os.path.isdir(fdir):
        return None
    for f in os.listdir(fdir):
        if f.startswith("current."):
            return os.path.join(fdir, f)
    return None


def _load_current_audio(file_id: str) -> AudioSegment:
    path = _get_current_path(file_id)
    if not path:
        raise FileNotFoundError(f"No current audio for file_id: {file_id}")
    return AudioSegment.from_file(path)


def _save_current_audio(file_id: str, audio: AudioSegment):
    fdir = _get_file_dir(file_id)
    current_path = _get_current_path(file_id)
    if current_path:
        os.remove(current_path)
    ext = file_registry[file_id]["ext"]
    new_path = os.path.join(fdir, f"current.{ext}")
    audio.export(new_path, format=ext)


def _push_undo(file_id: str):
    current_path = _get_current_path(file_id)
    if not current_path:
        return
    history_id = str(uuid.uuid4())
    fdir = _get_file_dir(file_id)
    history_dir = os.path.join(fdir, "history")
    os.makedirs(history_dir, exist_ok=True)
    ext = file_registry[file_id]["ext"]
    dest = os.path.join(history_dir, f"{history_id}.{ext}")
    shutil.copy2(current_path, dest)

    if file_id not in undo_stacks:
        undo_stacks[file_id] = []
    undo_stacks[file_id].append(history_id)

    if file_id in redo_stacks:
        redo_stacks[file_id] = []


def _compute_waveform(audio: AudioSegment, num_points: int = 2000) -> list:
    samples = np.array(audio.get_array_of_samples(), dtype=np.float64)
    channels = audio.channels

    if channels > 1:
        samples = samples.reshape((-1, channels))
        samples = np.max(np.abs(samples), axis=1)
    else:
        samples = np.abs(samples)

    total = len(samples)
    if total == 0:
        return []

    max_val = np.max(samples)
    if max_val > 0:
        samples = samples / max_val

    step = max(1, total // num_points)
    peaks = []
    for i in range(0, total, step):
        chunk = samples[i : i + step]
        if len(chunk) > 0:
            peak = float(np.max(chunk))
            if peak > 1.0:
                peak = 1.0
            peaks.append(peak)
    return peaks


def _stream_file(path: str) -> Response:
    file_size = os.path.getsize(path)
    range_header = request.headers.get("Range", None)

    ext = os.path.splitext(path)[1].lower()
    mime_map = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".flac": "audio/flac",
    }
    mime_type = mime_map.get(ext, "audio/mpeg")

    if range_header:
        range_match = range_header.replace("bytes=", "").split("-")
        start = int(range_match[0]) if range_match[0] else 0
        end = int(range_match[1]) if range_match[1] else file_size - 1
        start = max(0, min(start, file_size - 1))
        end = max(start, min(end, file_size - 1))
        length = end - start + 1

        def generate():
            with open(path, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk_size = min(CHUNK_SIZE, remaining)
                    data = f.read(chunk_size)
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        resp = Response(
            generate(),
            status=206,
            mimetype=mime_type,
            direct_passthrough=True,
        )
        resp.headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        resp.headers["Accept-Ranges"] = "bytes"
        resp.headers["Content-Length"] = str(length)
        return resp
    else:
        return send_file(path, as_attachment=False, mimetype=mime_type)


def create_app() -> Flask:
    app = Flask(__name__)
    
    cors_origins = os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
    CORS(app, origins=cors_origins, supports_credentials=True)
    _ensure_dirs()

    @app.errorhandler(Exception)
    def handle_exception(e):
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"{type(e).__name__}: {str(e)}"}), 500

    @app.route("/api/upload", methods=["POST"])
    def upload():
        if "file" not in request.files:
            return jsonify({"error": "No file provided"}), 400

        f = request.files["file"]
        if f.filename == "":
            return jsonify({"error": "Empty filename"}), 400
        if not _allowed_file(f.filename):
            return jsonify({"error": f"Unsupported format. Allowed: {ALLOWED_EXTENSIONS}"}), 400

        file_id = str(uuid.uuid4())
        ext = f.filename.rsplit(".", 1)[1].lower()
        original_name = secure_filename(f.filename)
        if not original_name:
            original_name = f"upload.{ext}"

        fdir = _get_file_dir(file_id)
        os.makedirs(fdir, exist_ok=True)

        original_path = os.path.join(fdir, f"original.{ext}")
        current_path = os.path.join(fdir, f"current.{ext}")

        try:
            f.save(original_path)
            shutil.copy2(original_path, current_path)

            audio = AudioSegment.from_file(current_path)
            duration = len(audio) / 1000.0
            channels = audio.channels
            sample_rate = audio.frame_rate
            waveform = _compute_waveform(audio)
        except Exception as e:
            shutil.rmtree(fdir, ignore_errors=True)
            return jsonify({"error": f"Cannot process audio file: {type(e).__name__}: {str(e)}"}), 400

        file_registry[file_id] = {
            "id": file_id,
            "filename": original_name,
            "ext": ext,
            "duration": duration,
            "channels": channels,
            "sample_rate": sample_rate,
        }

        return jsonify({
            "id": file_id,
            "filename": original_name,
            "duration": duration,
            "channels": channels,
            "sample_rate": sample_rate,
            "waveform": waveform,
        })

    @app.route("/api/waveform/<file_id>", methods=["GET"])
    def waveform(file_id):
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404
        try:
            audio = _load_current_audio(file_id)
        except FileNotFoundError:
            return jsonify({"error": "Audio file missing"}), 404
        peaks = _compute_waveform(audio)
        return jsonify({"file_id": file_id, "waveform": peaks})

    @app.route("/api/audio/<file_id>", methods=["GET"])
    def audio_stream(file_id):
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404
        current_path = _get_current_path(file_id)
        if not current_path or not os.path.exists(current_path):
            return jsonify({"error": "Audio file missing"}), 404
        return _stream_file(current_path)

    @app.route("/api/file/<file_id>", methods=["GET"])
    def file_download(file_id):
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404
        current_path = _get_current_path(file_id)
        if not current_path or not os.path.exists(current_path):
            return jsonify({"error": "Audio file missing"}), 404
        info = file_registry[file_id]
        return send_file(
            current_path,
            as_attachment=True,
            download_name=info["filename"],
        )

    @app.route("/api/edit", methods=["POST"])
    def edit():
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        file_id = data.get("file_id")
        operation = data.get("operation")
        params = data.get("params", {})

        if not file_id or not operation:
            return jsonify({"error": "file_id and operation are required"}), 400
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404
        if operation not in edit_service.OPERATIONS:
            return jsonify({"error": f"Unknown operation: {operation}"}), 400

        try:
            audio = _load_current_audio(file_id)

            if operation == "insert" and "clip_file_id" in params:
                clip_id = params["clip_file_id"]
                clip_audio = _load_current_audio(clip_id)
                params["clip_audio"] = clip_audio
                del params["clip_file_id"]

            if operation == "paste" and "clip_file_id" in params:
                clip_id = params["clip_file_id"]
                clip_audio = _load_current_audio(clip_id)
                params["clip_audio"] = clip_audio
                del params["clip_file_id"]

            if operation == "paste" and "clip_data" in clipboard and "clip_file_id" not in params:
                params["clip_audio"] = clipboard["clip_data"]

            if operation == "copy":
                clip = edit_service.OPERATIONS["copy"](audio, params)
                clipboard["clip_data"] = clip
                duration = len(audio) / 1000.0
                waveform = _compute_waveform(audio)
                return jsonify({
                    "file_id": file_id,
                    "duration": duration,
                    "waveform": waveform,
                    "message": "Copied to clipboard",
                })

            _push_undo(file_id)
            result_audio = edit_service.OPERATIONS[operation](audio, params)
            _save_current_audio(file_id, result_audio)

            duration = len(result_audio) / 1000.0
            waveform = _compute_waveform(result_audio)
            file_registry[file_id]["duration"] = duration

            return jsonify({
                "file_id": file_id,
                "duration": duration,
                "waveform": waveform,
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/process", methods=["POST"])
    def process():
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        file_id = data.get("file_id")
        operation = data.get("operation")
        params = data.get("params", {})

        if not file_id or not operation:
            return jsonify({"error": "file_id and operation are required"}), 400
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404

        try:
            audio = _load_current_audio(file_id)

            _push_undo(file_id)

            if operation == "denoise":
                strength = float(params.get("strength", 0.5))
                strength = max(0.0, min(1.0, strength))
                result_audio = process_service.denoise(audio, strength)

            elif operation == "silence_detect":
                threshold_db = float(params.get("threshold_db", -40.0))
                min_duration_ms = int(params.get("min_duration_ms", 500))
                segments = process_service.silence_detect(audio, threshold_db, min_duration_ms)
                return jsonify({
                    "file_id": file_id,
                    "segments": segments,
                    "count": len(segments),
                })

            elif operation == "eq":
                low_gain = float(params.get("low", 0.0))
                mid_gain = float(params.get("mid", 0.0))
                high_gain = float(params.get("high", 0.0))
                result_audio = process_service.eq(audio, low_gain, mid_gain, high_gain)

            elif operation == "compress":
                threshold = float(params.get("threshold", -20.0))
                ratio = float(params.get("ratio", 4.0))
                attack = float(params.get("attack", 10.0))
                release = float(params.get("release", 100.0))
                result_audio = process_service.compress(audio, threshold, ratio, attack, release)

            elif operation == "lufs_normalize":
                target_lufs = float(params.get("target_lufs", -14.0))
                result_audio = process_service.lufs_normalize(audio, target_lufs)

            else:
                return jsonify({"error": f"Unknown process operation: {operation}"}), 400

            _save_current_audio(file_id, result_audio)
            duration = len(result_audio) / 1000.0
            waveform = _compute_waveform(result_audio)
            file_registry[file_id]["duration"] = duration

            return jsonify({
                "file_id": file_id,
                "duration": duration,
                "waveform": waveform,
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/mix", methods=["POST"])
    def mix():
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        tracks = data.get("tracks", [])
        if not tracks:
            return jsonify({"error": "No tracks provided"}), 400

        try:
            track_list = []
            for t in tracks:
                file_id = t.get("file_id")
                if file_id not in file_registry:
                    return jsonify({"error": f"Track file_id not found: {file_id}"}), 404
                audio = _load_current_audio(file_id)
                track_list.append({
                    "audio": audio,
                    "start_ms": t.get("start_ms", 0),
                    "volume": t.get("volume", 0.0),
                    "muted": t.get("muted", False),
                })

            result_audio = mix_service.mix_tracks(track_list)

            mixed_id = str(uuid.uuid4())
            ext = "wav"
            fdir = _get_file_dir(mixed_id)
            os.makedirs(fdir, exist_ok=True)

            current_path = os.path.join(fdir, f"current.{ext}")
            result_audio.export(current_path, format=ext)

            file_registry[mixed_id] = {
                "id": mixed_id,
                "filename": f"mix_{mixed_id[:8]}.{ext}",
                "ext": ext,
                "duration": len(result_audio) / 1000.0,
                "channels": result_audio.channels,
                "sample_rate": result_audio.frame_rate,
            }

            duration = len(result_audio) / 1000.0
            waveform = _compute_waveform(result_audio)

            return jsonify({
                "file_id": mixed_id,
                "duration": duration,
                "waveform": waveform,
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/export", methods=["POST"])
    def export():
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        file_id = data.get("file_id")
        fmt = data.get("format", "mp3")
        bitrate = int(data.get("bitrate", 192))
        sample_rate = int(data.get("sample_rate", 44100))
        channels = int(data.get("channels", 2))

        if not file_id or file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404

        current_path = _get_current_path(file_id)
        if not current_path:
            return jsonify({"error": "No current audio file"}), 404

        try:
            result = export_service.export_audio(
                current_path,
                OUTPUT_DIR,
                format=fmt,
                bitrate=bitrate,
                sample_rate=sample_rate,
                channels=channels,
            )
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/download/<export_id>", methods=["GET"])
    def download(export_id):
        for f in os.listdir(OUTPUT_DIR):
            if f.startswith(export_id + "."):
                path = os.path.join(OUTPUT_DIR, f)
                return send_file(path, as_attachment=True, download_name=f)
        return jsonify({"error": "Export file not found"}), 404

    @app.route("/api/batch", methods=["POST"])
    def batch():
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        operations = data.get("operations", [])
        if not operations:
            return jsonify({"error": "No operations provided"}), 400

        def executor(op):
            op_type = op.get("type")
            file_id = op.get("file_id")
            params = op.get("params", {})

            if op_type == "edit":
                audio = _load_current_audio(file_id)
                operation = params.get("operation")
                op_params = params.get("params", {})
                result = edit_service.OPERATIONS[operation](audio, op_params)
                _save_current_audio(file_id, result)
                return {"duration": len(result) / 1000.0}

            elif op_type == "process":
                audio = _load_current_audio(file_id)
                proc_op = params.get("operation")
                proc_params = params.get("params", {})
                if proc_op == "denoise":
                    result = process_service.denoise(audio, float(proc_params.get("strength", 0.5)))
                elif proc_op == "eq":
                    result = process_service.eq(
                        audio,
                        float(proc_params.get("low", 0.0)),
                        float(proc_params.get("mid", 0.0)),
                        float(proc_params.get("high", 0.0)),
                    )
                elif proc_op == "compress":
                    result = process_service.compress(
                        audio,
                        float(proc_params.get("threshold", -20.0)),
                        float(proc_params.get("ratio", 4.0)),
                        float(proc_params.get("attack", 10.0)),
                        float(proc_params.get("release", 100.0)),
                    )
                elif proc_op == "lufs_normalize":
                    result = process_service.lufs_normalize(
                        audio,
                        float(proc_params.get("target_lufs", -14.0)),
                    )
                else:
                    raise ValueError(f"Unknown process operation: {proc_op}")
                _save_current_audio(file_id, result)
                return {"duration": len(result) / 1000.0}

            else:
                raise ValueError(f"Unknown operation type: {op_type}")

        task_id = batch_service.create_batch_task(operations)
        batch_service.run_batch(task_id, executor)

        return jsonify({
            "task_id": task_id,
            "status": "started",
            "total": len(operations),
        })

    @app.route("/api/batch/<task_id>/status", methods=["GET"])
    def batch_status(task_id):
        result = batch_service.get_batch_status(task_id)
        if not result:
            return jsonify({"error": "Batch task not found"}), 404
        return jsonify(result)

    @app.route("/api/undo/<file_id>", methods=["POST"])
    def undo(file_id):
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404

        stack = undo_stacks.get(file_id, [])
        if not stack:
            return jsonify({"error": "Nothing to undo"}), 400

        history_id = stack.pop()
        current_path = _get_current_path(file_id)

        if file_id not in redo_stacks:
            redo_stacks[file_id] = []
        redo_stacks[file_id].append(history_id)

        fdir = _get_file_dir(file_id)
        ext = file_registry[file_id]["ext"]
        history_path = os.path.join(fdir, "history", f"{history_id}.{ext}")

        if not os.path.exists(history_path):
            return jsonify({"error": "History file missing"}), 500

        if current_path:
            os.remove(current_path)
        shutil.copy2(history_path, os.path.join(fdir, f"current.{ext}"))

        try:
            audio = _load_current_audio(file_id)
            duration = len(audio) / 1000.0
            waveform = _compute_waveform(audio)
            file_registry[file_id]["duration"] = duration
        except Exception:
            duration = file_registry[file_id]["duration"]
            waveform = []

        return jsonify({
            "file_id": file_id,
            "duration": duration,
            "waveform": waveform,
            "can_undo": len(undo_stacks.get(file_id, [])) > 0,
            "can_redo": len(redo_stacks.get(file_id, [])) > 0,
        })

    @app.route("/api/redo/<file_id>", methods=["POST"])
    def redo(file_id):
        if file_id not in file_registry:
            return jsonify({"error": "File not found"}), 404

        stack = redo_stacks.get(file_id, [])
        if not stack:
            return jsonify({"error": "Nothing to redo"}), 400

        history_id = stack.pop()
        undo_stacks.setdefault(file_id, []).append(history_id)

        fdir = _get_file_dir(file_id)
        ext = file_registry[file_id]["ext"]
        history_path = os.path.join(fdir, "history", f"{history_id}.{ext}")

        if not os.path.exists(history_path):
            return jsonify({"error": "History file missing"}), 500

        current_path = _get_current_path(file_id)
        if current_path:
            os.remove(current_path)
        shutil.copy2(history_path, os.path.join(fdir, f"current.{ext}"))

        try:
            audio = _load_current_audio(file_id)
            duration = len(audio) / 1000.0
            waveform = _compute_waveform(audio)
            file_registry[file_id]["duration"] = duration
        except Exception:
            duration = file_registry[file_id]["duration"]
            waveform = []

        return jsonify({
            "file_id": file_id,
            "duration": duration,
            "waveform": waveform,
            "can_undo": len(undo_stacks.get(file_id, [])) > 0,
            "can_redo": len(redo_stacks.get(file_id, [])) > 0,
        })

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("FLASK_PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=True)
