import os
import secrets
from flask import Flask, request, jsonify
import cloudinary
import cloudinary.uploader

app = Flask(__name__)

CHANNELS = [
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
        "status": "running"
    })

@app.route("/channels")
def channels():
    return jsonify({
        "count": len(CHANNELS),
        "channels": CHANNELS
    })

@app.route("/search")
def search():
    query = request.args.get("q", "GTA 6 funny moments")
    from urllib.parse import quote_plus

    return jsonify({
        "status": "success",
        "query": query,
        "youtube_page": "https://www.youtube.com/results?search_query=" + quote_plus(query),
        "message": "Поисковая ссылка создана. Извлечение видео пока не настроено."
    })
    

@app.route("/videos")
def videos():
    import xml.etree.ElementTree as ET
    import requests

    results = []
    errors = []

    for channel in CHANNELS:
        channel_id = channel.get("channel_id")

        if not channel_id:
            continue

        try:
            rss_url = (
                "https://www.youtube.com/feeds/videos.xml"
                "?channel_id=" + channel_id
            )

            response = requests.get(rss_url, timeout=20)
            response.raise_for_status()

            root = ET.fromstring(response.text)

            ns = {
                "atom": "http://www.w3.org/2005/Atom",
                "yt": "http://www.youtube.com/xml/schemas/2015"
            }

            for entry in root.findall("atom:entry", ns):
                results.append({
                    "channel": channel["name"],
                    "title": entry.findtext(
                        "atom:title", default="", namespaces=ns
                    ),
                    "video_id": entry.findtext(
                        "yt:videoId", default="", namespaces=ns
                    ),
                    "published": entry.findtext(
                        "atom:published", default="", namespaces=ns
                    )
                })

        except Exception:
            errors.append(channel["name"])

    return jsonify({
        "status": "success",
        "count": len(results),
        "videos": results,
        "errors": errors
    })


@app.route("/upload", methods=["POST"])
def upload():
    token = os.environ.get("UPLOAD_TOKEN")
    if not token:
        return jsonify({"error": "UPLOAD_TOKEN не настроен"}), 503

    provided_token = request.headers.get("X-Upload-Token", "")
    if not secrets.compare_digest(provided_token, token):
        return jsonify({"error": "Нет доступа"}), 401

    video = request.files.get("file")
    if not video:
        return jsonify({"error": "Файл не найден"}), 400

    cloudinary.config(
        cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
        api_key=os.environ.get("CLOUDINARY_API_KEY"),
        api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
        secure=True
    )

    try:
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
        return jsonify({"error": "Не удалось загрузить видео"}), 500