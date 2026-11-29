
import os
import secrets
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests
import cloudinary
import cloudinary.uploader

from flask import Flask, request, jsonify

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

CHANNELS = [
    {
        "name": "IShowSpeed",
        "url": "https://www.youtube.com/@IShowSpeed",
        "channel_id": "UCWsDFcIhY2DBi3GB5uykGXA"
    },
    {
        "name": "Typical Gamer",
        "url": "https://www.youtube.com/@TypicalGamer",
        "channel_id": "UC2wKfjlioOCLP4xQMOWNcgg"
    },
    {
        "name": "Kai Cenat",
        "url": "https://www.youtube.com/@KaiCenat",
        "channel_id": "UCoEmptob-eEGKk18c2VplJg"
    },
    {
        "name": "Windah Basudara",
        "url": "https://www.youtube.com/@WindahBasudara",
        "channel_id": "UCoIiiHof6BJ85PLuLkuxuhw"
    },
    {
        "name": "Gameplayrj",
        "url": "https://www.youtube.com/@Gameplayrj",
        "channel_id": "UCJAbkIY17zAmCTNQHH0bQoQ"
    },
    {
        "name": "Scrachit Gaming",
        "url": "https://www.youtube.com/@scrachitgaming",
        "channel_id": "UCJHNShrJLCXF2_Fawq_VO7Q"
    },
    {
        "name": "Ярос Нефрит",
        "url": "https://www.youtube.com/results?search_query=Ярос+Нефрит",
        "channel_id": "UC9naO2dNeRRlya4IBdozPsQ"
    }
]

@app.route("/")
def home():
    return jsonify({
        "project": "GTA 6 Clips",
        "status": "running",
        "channels": len(CHANNELS),
        "message": "Сервер работает"
    })


@app.route("/channels")
def channels():
    return jsonify({
        "status": "success",
        "count": len(CHANNELS),
        "channels": CHANNELS
    })


@app.route("/search")
def search():
    query = request.args.get("q", "GTA 6 funny moments")
    return jsonify({
        "status": "success",
        "query": query,
        "youtube_page": (
            "https://www.youtube.com/results?search_query="
            + quote_plus(query)
        )
    })



@app.route("/videos")
def videos():
    import xml.etree.ElementTree as ET
    import requests
    import re

    results = []
    errors = []

    keywords = [
        "gta 6",
        "gta vi",
        "grand theft auto 6",
        "grand theft auto vi",
        "gta6"
    ]

    namespaces = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015"
    }

    for channel in CHANNELS:
        channel_id = channel.get("channel_id")

        if not channel_id:
            continue

        feed_url = (
            "https://www.youtube.com/feeds/videos.xml?channel_id="
            + channel_id
        )

        try:
            response = requests.get(
                feed_url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=20
            )
            response.raise_for_status()

            root = ET.fromstring(response.text)

            for entry in root.findall("atom:entry", namespaces):
                title = entry.findtext(
                    "atom:title", default="", namespaces=namespaces
                )

                video_id = entry.findtext(
                    "yt:videoId", default="", namespaces=namespaces
                )

                published = entry.findtext(
                    "atom:published", default="", namespaces=namespaces
                )

                searchable = title.lower()

                if not any(word in searchable for word in keywords):
                    continue

                results.append({
                    "channel": channel["name"],
                    "title": title,
                    "video_id": video_id,
                    "url": "https://www.youtube.com/watch?v=" + video_id,
                    "published": published
                })

        except Exception:
            errors.append(channel["name"])

    return jsonify({
        "status": "success",
        "count": len(results),
        "videos": results,
        "errors": errors,
        "filter": "GTA 6"
    })



@app.route("/upload", methods=["POST"])
def upload():
    token = os.environ.get("UPLOAD_TOKEN", "")
    provided_token = request.headers.get("X-Upload-Token", "")

    if not token:
        return jsonify({"error": "UPLOAD_TOKEN не настроен"}), 503

    if not secrets.compare_digest(provided_token, token):
        return jsonify({"error": "Нет доступа"}), 401

    video = request.files.get("file")

    if not video:
        return jsonify({"error": "Видео не найдено"}), 400

    required = [
        "CLOUDINARY_CLOUD_NAME",
        "CLOUDINARY_API_KEY",
        "CLOUDINARY_API_SECRET"
    ]

    if not all(os.environ.get(key) for key in required):
        return jsonify({"error": "Настройки Cloudinary неполные"}), 503

    try:
        cloudinary.config(
            cloud_name=os.environ["CLOUDINARY_CLOUD_NAME"],
            api_key=os.environ["CLOUDINARY_API_KEY"],
            api_secret=os.environ["CLOUDINARY_API_SECRET"],
            secure=True
        )

        result = cloudinary.uploader.upload(
            video,
            resource_type="video",
            folder="gta6clips"
        )

        return jsonify({
            "status": "success",
            "video_url": result.get("secure_url"),
            "message": "Видео загружено в Cloudinary"
        })

    except Exception:
        return jsonify({
            "error": "Ошибка загрузки видео в Cloudinary"
        }), 500


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({"error": "Файл слишком большой. Максимум 500 МБ."}), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
