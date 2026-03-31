import os

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

from youtube_m4a import download_youtube_m4a
from youtube_search import search_videos

load_dotenv()

app = Flask(__name__)

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio_public")
os.makedirs(AUDIO_DIR, exist_ok=True)
_AUDIO_EXT = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac"}


@app.get("/audio/<filename>")
def serve_audio(filename):
    """
    Serve arquivos de áudio da pasta audio_public para URL direta (ex.: Alexa + ngrok).
    Ex.: https://SEU_TUNEL.ngrok-free.app/audio/exemplo.m4a
    """
    base = os.path.normpath(os.path.abspath(AUDIO_DIR))
    safe = secure_filename(filename)
    if not safe:
        abort(404)
    ext = os.path.splitext(safe)[1].lower()
    if ext not in _AUDIO_EXT:
        abort(404)
    full = os.path.normpath(os.path.join(base, safe))
    if not full.startswith(base) or not os.path.isfile(full):
        abort(404)
    return send_from_directory(base, safe, mimetype=_AUDIO_EXT[ext])


@app.get("/")
def index():
    return render_template("index.html", videos=None, query="", error=None, embed_id=None)


@app.post("/buscar")
def buscar():
    query = (request.form.get("query") or "").strip()
    if not query:
        return render_template(
            "index.html",
            videos=None,
            query="",
            error="Digite o nome de uma música ou artista.",
            embed_id=None,
        )
    try:
        videos = search_videos(query, max_results=10)
    except ValueError as e:
        return render_template(
            "index.html",
            videos=None,
            query=query,
            error=str(e),
            embed_id=None,
        )
    except Exception as e:
        return render_template(
            "index.html",
            videos=None,
            query=query,
            error=f"Erro na busca: {e}",
            embed_id=None,
        )

    if not videos:
        return render_template(
            "index.html",
            videos=None,
            query=query,
            error="Nenhum vídeo encontrado para essa busca.",
            embed_id=None,
        )

    embed_id = videos[0]["video_id"]
    return render_template(
        "index.html",
        videos=videos,
        query=query,
        error=None,
        embed_id=embed_id,
    )


@app.post("/api/search")
def api_search():
    if not request.is_json:
        return jsonify({"ok": False, "error": "Content-Type deve ser application/json"}), 400
    body = request.get_json(silent=True) or {}
    query = (body.get("query") or "").strip()
    max_results = body.get("max_results", 10)
    try:
        max_results = int(max_results)
    except (TypeError, ValueError):
        max_results = 10

    if not query:
        return jsonify({"ok": False, "error": "Campo \"query\" é obrigatório."}), 400

    try:
        videos = search_videos(query, max_results=max_results)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502

    payload = [
        {
            "videoId": v["video_id"],
            "title": v["title"],
            "channel": v["channel"],
            "thumbnailUrl": v["thumbnail_url"],
            "watchUrl": v["watch_url"],
            "embedUrl": v["embed_url"],
        }
        for v in videos
    ]
    return jsonify({"ok": True, "query": query, "videos": payload})


@app.post("/api/download-audio")
@app.post("/api/download-mp3")
def api_download_audio():
    """
    Baixa o áudio do vídeo como M4A (AAC) e devolve URL direta para /audio/<ficheiro>.
    /api/download-mp3 mantido como alias (também gera M4A).
    Requer FFmpeg no PATH. Uso recomendado: apenas testes / TCC com conteúdo autorizado.
    """
    if not request.is_json:
        return jsonify({"ok": False, "error": "Content-Type deve ser application/json"}), 400
    body = request.get_json(silent=True) or {}
    video_id = (body.get("video_id") or body.get("videoId") or "").strip()
    if not video_id:
        return jsonify({"ok": False, "error": 'Campo "video_id" é obrigatório.'}), 400

    try:
        filename, title = download_youtube_m4a(video_id, AUDIO_DIR)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except RuntimeError as e:
        return jsonify({"ok": False, "error": str(e)}), 502

    audio_path = url_for("serve_audio", filename=filename)
    direct_url = url_for("serve_audio", filename=filename, _external=True)
    return jsonify(
        {
            "ok": True,
            "filename": filename,
            "title": title,
            "audio_path": audio_path,
            "direct_url": direct_url,
        }
    )


def create_app():
    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
