import os
import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

CHANNELS = [
    {"name": "IShowSpeed", "url": "https://www.youtube.com/@IShowSpeed"},
    {"name": "Typical Gamer", "url": "https://www.youtube.com/@TypicalGamer"},
    {"name": "Kai Cenat", "url": "https://www.youtube.com/@KaiCenat"},
    {"name": "Windah Basudara", "url": "https://www.youtube.com/@WindahBasudara"},
    {"name": "Gameplayrj", "url": "https://www.youtube.com/@Gameplayrj"},
    {"name": "Scrachit Gaming", "url": "https://www.youtube.com/@scrachitgaming"},
    {"name": "Ярос Нефрит", "url": "https://www.youtube.com/results?search_query=Ярос+Нефрит"},
    {"name": "AmoRe", "url": "https://www.youtube.com/results?search_query=AmoRe+GTA"},
    {"name": "Kuzma671games", "url": "https://www.youtube.com/results?search_query=Kuzma671games"},
    {"name": "Джел", "url": "https://www.youtube.com/@prostojell"}
]

@app.route("/")
def home():
    return jsonify({
        "project": "GTA 6 Clips",
        "status": "running",
        "message": "YouTube channel tracker is ready"
    })

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

@app.route("/channels")
def channels():
    return jsonify({
        "count": len(CHANNELS),
        "channels": CHANNELS
    })

@app.route("/search")
def search_youtube():
    query = request.args.get("q", "GTA 6 funny moments")
    return jsonify({
        "status": "ready",
        "query": query,
        "search_url": "https://www.youtube.com/results?search_query="
                      + requests.utils.quote(query)
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)