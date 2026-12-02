import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from flask import Flask, after_this_request, jsonify, render_template, request, send_file
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "50")) * 1024 * 1024

VIDEO_INPUT = {"mp4", "mov", "mkv", "webm", "avi", "mpeg", "mpg"}
AUDIO_INPUT = {"mp3", "wav", "m4a", "aac", "flac", "ogg", "opus"}
ALLOWED_INPUT = VIDEO_INPUT | AUDIO_INPUT
VIDEO_OUTPUT = {"mp4", "webm", "mkv"}
AUDIO_OUTPUT = {"mp3", "wav", "m4a", "ogg"}
ALL_OUTPUT = VIDEO_OUTPUT | AUDIO_OUTPUT
TIMEOUT = int(os.getenv("CONVERSION_TIMEOUT_SECONDS", "120"))


@app.get("/")
def index():
    return render_template("index.html", max_mb=app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024))


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify(error="ファイルが大きすぎます。上限を確認してください。"), 413


@app.post("/convert")
def convert():
    uploaded = request.files.get("file")
    target = request.form.get("format", "").lower().strip()
    if not uploaded or not uploaded.filename:
        return jsonify(error="変換するファイルを選択してください。"), 400

    filename = secure_filename(uploaded.filename)
    source_ext = Path(filename).suffix.lower().lstrip(".")
    if source_ext not in ALLOWED_INPUT:
        return jsonify(error="対応していない入力形式です。"), 400
    if target not in ALL_OUTPUT:
        return jsonify(error="対応していない出力形式です。"), 400
    if source_ext in AUDIO_INPUT and target in VIDEO_OUTPUT:
        return jsonify(error="音声ファイルから動画への変換には対応していません。"), 400

    temp_dir = tempfile.mkdtemp(prefix="youverter_")
    source = Path(temp_dir) / ("input." + source_ext)
    output = Path(temp_dir) / ("output." + target)
    try:
        uploaded.save(source)
        if not source.stat().st_size:
            return jsonify(error="空のファイルは変換できません。"), 400

        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
               "-y", "-i", str(source), "-map_metadata", "-1", "-map_chapters", "-1"]
        if target in VIDEO_OUTPUT:
            if target == "webm":
                cmd += ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "5",
                        "-b:v", "1M", "-c:a", "libopus"]
            else:
                cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k"]
            cmd += ["-movflags", "+faststart"] if target == "mp4" else []
        else:
            cmd += ["-vn"]
            codecs = {
                "mp3": ["-c:a", "libmp3lame", "-b:a", "192k"],
                "wav": ["-c:a", "pcm_s16le"],
                "m4a": ["-c:a", "aac", "-b:a", "192k"],
                "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
            }
            cmd += codecs[target]
        cmd += ["-threads", "2", str(output)]
        try:
            subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, check=True)
        except subprocess.TimeoutExpired:
            return jsonify(error="変換が制限時間を超えました。短いファイルでお試しください。"), 408
        except subprocess.CalledProcessError:
            return jsonify(error="変換に失敗しました。ファイル形式や破損の有無を確認してください。"), 422

        if not output.exists() or output.stat().st_size == 0:
            return jsonify(error="出力ファイルを作成できませんでした。"), 422

        @after_this_request
        def cleanup(response):
            response.call_on_close(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
            return response

        download_name = f"{Path(filename).stem or 'converted'}.{target}"
        return send_file(output, as_attachment=True, download_name=download_name)
    finally:
        if not output.exists() or output.stat().st_size == 0:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
