import os
import re
import secrets
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from flask import Flask, jsonify, request
import cloudinary
import cloudinary.uploader

app = Flask(__name__)

# Existing channel list from the project checkpoint.
# Verify channel IDs before relying on the results.
CHANNELS = [
    {"name": "IShowSpeed", "id": "UCWsDFcIhY2DBi3GB5uykGXA"},
    {"name": "Typical Gamer", "id": "UC2wKfjlioOCLP4xQMOWNcgg"},
    {"name": "Kai Cenat", "id": "UCoEmptob-eEGKk18c2VplJg"},
    {"name": "Windah Basudara", "id": "UCoIiiHof6BJ85PLuLkuxuhw"},
    {"name": "Gameplayrj", "id": "UCJAbkIY17zAmCTNQHH0bQoQ"},
    {"name": "Scrachit Gaming", "id": "UCJHNShrJLCXF2_Fawq_VO7Q"},
    {"name": "Ярос Нефрит", "id": "UC9naO2dNeRRlya4IBdozPsQ"},
]

GTA_TERMS = (
    "gta 6",
    "gta6",
    "gta vi",
    "grand theft auto 6",
    "grand theft auto vi",
)
REQUEST_TIMEOUT = 20


def configure_cloudinary():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True,
    )


def is_gta6_title(title):
    normalized = re.sub(r"\s+", " ", (title or "").lower())
    return any(term in normalized for term in GTA_TERMS)


def fetch_channel_videos(channel):
    """Read a public YouTube RSS feed; this only checks titles, not video contents."""
    feed_url = (
        "https://www.youtube.com/feeds/videos.xml?channel_id="
        + quote(channel["id"])
    )
    response = requests.get(
        feed_url,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": "GTA6Clips/1.0"},
    )
    response.raise_for_status()

    root = ET.fromstring(response.content)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
    }

    results = []
    for entry in root.findall("atom:entry", ns):
        title = entry.findtext("atom:title", default="", namespaces=ns)
        video_id = entry.findtext("yt:videoId", default="", namespaces=ns)
        published = entry.findtext("atom:published", default="", namespaces=ns)
        if not video_id or not is_gta6_title(title):
            continue

        results.append({
            "channel": channel["name"],
            "title": title,
            "published": published,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "video_id": video_id,
        })
    return results


@app.get("/")
def home():
    return jsonify({
        "message": "GTA 6 Clips agent is running",
        "status": "running",
        "note": "RSS title search only; automatic clipping is not implemented.",
    })


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/channels")
def channels():
    return jsonify({"count": len(CHANNELS), "channels": CHANNELS})


@app.get("/search")
def search():
    query = request.args.get("q", "GTA 6")
    return jsonify({
        "query": query,
        "youtube_search_url": "https://www.youtube.com/results?search_query="
        + quote(query),
    })


@app.get("/videos")
def videos():
    videos_found = []
    errors = []

    for channel in CHANNELS:
        try:
            videos_found.extend(fetch_channel_videos(channel))
        except requests.RequestException as exc:
            errors.append({"channel": channel["name"], "error": str(exc)})
        except ET.ParseError:
            errors.append({"channel": channel["name"], "error": "Invalid RSS feed"})

    videos_found.sort(key=lambda item: item.get("published", ""), reverse=True)
    return jsonify({
        "count": len(videos_found),
        "videos": videos_found,
        "errors": errors,
        "note": "Matches are based on video titles only; channel IDs should be verified.",
    })


@app.post("/upload")
def upload():
    expected_token = os.getenv("UPLOAD_TOKEN")
    supplied_token = request.headers.get("X-Upload-Token", "")

    if not expected_token:
        return jsonify({"error": "UPLOAD_TOKEN is not configured"}), 503
    if not secrets.compare_digest(supplied_token, expected_token):
        return jsonify({"error": "Unauthorized"}), 401

    uploaded_file = request.files.get("file")
    if not uploaded_file:
        return jsonify({"error": "Send a file in the 'file' field"}), 400

    allowed_extensions = {".mp4", ".mov", ".m4v", ".webm"}
    filename = uploaded_file.filename or ""
    extension = os.path.splitext(filename)[1].lower()
    if extension not in allowed_extensions:
        return jsonify({"error": "Allowed formats: MP4, MOV, M4V, WEBM"}), 400

    if not (
        os.getenv("CLOUDINARY_CLOUD_NAME")
        and os.getenv("CLOUDINARY_API_KEY")
        and os.getenv("CLOUDINARY_API_SECRET")
    ):
        return jsonify({"error": "Cloudinary environment variables are not configured"}), 503

    try:
        configure_cloudinary()
        result = cloudinary.uploader.upload(
            uploaded_file,
            resource_type="video",
            folder="gta6clips",
        )
        return jsonify({
            "status": "uploaded",
            "url": result.get("secure_url"),
            "public_id": result.get("public_id"),
        })
    except Exception:
        app.logger.exception("Cloudinary upload failed")
        return jsonify({"error": "Cloudinary upload failed; check Render logs"}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
