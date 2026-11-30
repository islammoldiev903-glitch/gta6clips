import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path

import requests
import cloudinary
import cloudinary.uploader
import imageio_ffmpeg
from flask import Flask, jsonify, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024

CHANNELS = [
    {"name": "IShowSpeed", "id": "UCWsDFcIhY2DBi3GB5uykGXA"},
    {"name": "Typical Gamer", "id": "UC2wKfjlioOCLP4xQMOWNcgg"},
    {"name": "Kai Cenat", "id": "UCoEmptob-eEGKk18c2VplJg"},
    {"name": "Windah Basudara", "id": "UCoIiiHof6BJ85PLuLkuxuhw"},
    {"name": "Gameplayrj", "id": "UCJAbkIY17zAmCTNQHH0bQoQ"},
    {"name": "Scrachit Gaming", "id": "UCJHNShrJLCXF2_Fawq_VO7Q"},
    {"name": "Ярос Нефрит", "id": "UC9naO2dNeRRlya4IBdozPsQ"},
]
GTA_TERMS = ("gta 6", "gta6", "gta vi", "grand theft auto 6", "grand theft auto vi")
ALLOWED = {".mp4", ".mov", ".m4v", ".webm"}


def authorized():
    expected = os.getenv("UPLOAD_TOKEN", "")
    supplied = request.headers.get("X-Upload-Token", "")
    return bool(expected) and secrets.compare_digest(expected, supplied)


def configure_cloudinary():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True,
    )


def ffmpeg(*args):
    binary = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run(
        [binary, *map(str, args)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def srt_time(seconds):
    ms = max(0, int(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_srt(segments, clip_start, clip_end):
    lines = []
    index = 1
    for segment in segments:
        start = float(segment.get("start", 0))
        end = float(segment.get("end", start + 1))
        text = re.sub(r"\s+", " ", segment.get("text", "")).strip()
        # Keep only captions that overlap the selected 15–20 second section.
        left, right = max(start, clip_start), min(end, clip_end)
        if not text or right <= left:
            continue
        lines.extend([
            str(index),
            f"{srt_time(left - clip_start)} --> {srt_time(right - clip_start)}",
            text,
            "",
        ])
        index += 1
    return "\n".join(lines)


@app.get("/")
def home():
    return jsonify({
        "message": "GTA 6 Clips agent is running",
        "status": "running",
        "features": ["RSS title search", "Cloudinary upload", "manual-timecode vertical clip with English captions"],
        "limitation": "Automatic highlight detection is not included yet.",
    })


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/channels")
def channels():
    return jsonify({"count": len(CHANNELS), "channels": CHANNELS})


@app.get("/videos")
def videos():
    import xml.etree.ElementTree as ET
    found, errors = [], []
    for channel in CHANNELS:
        url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel["id"]
        try:
            response = requests.get(url, timeout=20, headers={"User-Agent": "GTA6Clips/1.0"})
            response.raise_for_status()
            root = ET.fromstring(response.content)
            ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
            for entry in root.findall("a:entry", ns):
                title = entry.findtext("a:title", "", ns)
                if any(term in title.lower() for term in GTA_TERMS):
                    vid = entry.findtext("yt:videoId", "", ns)
                    found.append({
                        "channel": channel["name"],
                        "title": title,
                        "published": entry.findtext("a:published", "", ns),
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "video_id": vid,
                    })
        except Exception as exc:
            errors.append({"channel": channel["name"], "error": str(exc)})
    found.sort(key=lambda x: x.get("published", ""), reverse=True)
    return jsonify({"count": len(found), "videos": found, "errors": errors})


@app.get("/upload-page")
def upload_page():
    return """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GTA 6 Clips</title><style>
body{font:16px system-ui;max-width:560px;margin:28px auto;padding:0 16px}
input,button{display:block;width:100%;box-sizing:border-box;padding:12px;margin:10px 0}
</style><body><h2>Загрузка видео в Cloudinary</h2>
<form id="f"><input id="v" type="file" accept="video/*" required>
<input id="t" type="password" placeholder="UPLOAD_TOKEN" required>
<button>Загрузить видео</button></form><pre id="o"></pre>
<script>
f.onsubmit=async e=>{e.preventDefault();let d=new FormData();d.append('file',v.files[0]);
o.textContent='Загрузка…';try{let r=await fetch('/upload',{method:'POST',headers:{'X-Upload-Token':t.value},body:d});
let j=await r.json();o.textContent=r.ok?j.url:JSON.stringify(j)}catch(x){o.textContent='Ошибка загрузки'}};
</script></body></html>"""


@app.post("/upload")
def upload():
    if not authorized():
        return jsonify({"error": "Unauthorized"}), 401
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Send a file in field 'file'"}), 400
    if Path(file.filename or "").suffix.lower() not in ALLOWED:
        return jsonify({"error": "Allowed: MP4, MOV, M4V, WEBM"}), 400
    if not all(os.getenv(k) for k in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")):
        return jsonify({"error": "Cloudinary environment variables missing"}), 503
    try:
        configure_cloudinary()
        result = cloudinary.uploader.upload(file, resource_type="video", folder="gta6clips")
        return jsonify({"status": "uploaded", "url": result.get("secure_url"), "public_id": result.get("public_id")})
    except Exception:
        app.logger.exception("Cloudinary upload failed")
        return jsonify({"error": "Cloudinary upload failed; check Render logs"}), 502


@app.post("/make-short")
def make_short():
    """
    User supplies a legally obtained source video and start_seconds.
    Produces a 15–20s 9:16 MP4 with English speech captions.
    Requires OPENAI_API_KEY. This does NOT automatically discover highlights.
    """
    if not authorized():
        return jsonify({"error": "Unauthorized"}), 401
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return jsonify({"error": "OPENAI_API_KEY is not configured in Render Environment"}), 503

    source = request.files.get("file")
    if not source:
        return jsonify({"error": "Send source video in field 'file'"}), 400
    if Path(source.filename or "").suffix.lower() not in ALLOWED:
        return jsonify({"error": "Allowed: MP4, MOV, M4V, WEBM"}), 400

    try:
        start = float(request.form.get("start_seconds", "0"))
        duration = float(request.form.get("duration_seconds", "20"))
    except ValueError:
        return jsonify({"error": "start_seconds and duration_seconds must be numbers"}), 400
    if start < 0 or not 15 <= duration <= 20:
        return jsonify({"error": "Use start_seconds >= 0 and duration_seconds from 15 to 20"}), 400

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            ext = Path(source.filename).suffix.lower() or ".mp4"
            input_path = temp / ("source" + ext)
            audio_path = temp / "audio.mp3"
            output_path = temp / "short.mp4"
            subtitle_path = temp / "captions.srt"
            source.save(input_path)

            # Extract only the requested segment's audio to keep processing lighter.
            ffmpeg("-ss", start, "-i", input_path, "-t", duration,
                   "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", audio_path, "-y")

            with audio_path.open("rb") as audio:
                transcript = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"],
                )

            # Whisper timestamps are used for caption timing. This transcribes speech;
            # it does not translate non-English speech into English.
            segments = getattr(transcript, "segments", None) or []
            segment_dicts = [
                {"start": item.start, "end": item.end, "text": item.text}
                for item in segments
            ]
            subtitle_path.write_text(make_srt(segment_dicts, 0, duration), encoding="utf-8")

            # Scale to fill a vertical 9:16 frame and burn in readable captions.
            escaped_sub = str(subtitle_path).replace("\\", "/").replace(":", r"\:")
            video_filter = (
                "scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,setsar=1,"
                f"subtitles='{escaped_sub}':force_style='FontName=Arial,FontSize=18,"
                "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,"
                "Outline=2,Shadow=1,Alignment=2,MarginV=110'"
            )
            ffmpeg("-ss", start, "-i", input_path, "-t", duration,
                   "-vf", video_filter, "-c:v", "libx264", "-preset", "ultrafast",
                   "-crf", "25", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                   output_path, "-y")

            configure_cloudinary()
            uploaded = cloudinary.uploader.upload(
                str(output_path), resource_type="video", folder="gta6clips/shorts"
            )
            return jsonify({
                "status": "created",
                "url": uploaded.get("secure_url"),
                "duration_seconds": duration,
                "format": "9:16",
                "captions": "speech transcription; source-language speech is not translated",
                "important": "You selected the start time manually; automatic highlight detection is not included.",
            })
    except Exception:
        app.logger.exception("Short generation failed")
        return jsonify({"error": "Short generation failed. Check Render logs and service memory."}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
