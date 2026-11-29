import os
import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({
        "project": "GTA 6 Clips",
        "status": "running",
        "message": "YouTube search agent is ready"
    })

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

@app.route("/search")
def search_youtube():
    query = request.args.get("q", "GTA 6 funny moments")

    url = "https://www.youtube.com/results"
    try:
        response = requests.get(
            url,
            params={"search_query": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15
        )

        return jsonify({
            "status": "success",
            "query": query,
            "youtube_page": response.url,
            "message": "Search page opened. Video extraction is not enabled."
        })

    except requests.RequestException as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)