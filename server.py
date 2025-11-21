import os
import tempfile
import threading
import atexit
from flask import Flask, request, send_file, jsonify, after_this_request
from flask_cors import CORS
from a4f_local import A4F

app = Flask(__name__)
CORS(app, origins="*")  # allow frontend access

client = A4F()

# track temp files
_temp_files = set()
_lock = threading.Lock()

def _register_temp(path):
    with _lock:
        _temp_files.add(path)

def _cleanup_temp_files():
    with _lock:
        for p in list(_temp_files):
            try:
                os.remove(p)
            except:
                pass
        _temp_files.clear()

atexit.register(_cleanup_temp_files)

@app.route("/")
def index():
    return {"status": "ok", "msg": "TTS server running"}

@app.route("/tts", methods=["POST"])
def tts():
    try:
        data = request.get_json(force=True)
        text = data.get("text")
        voice = data.get("voice", "alloy")

        if not text:
            return jsonify({"error": "Missing text"}), 400

        audio_bytes = client.audio.speech.create(
            model="tts-1",
            input=text,
            voice=voice
        )

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp.write(audio_bytes)
        tmp.flush()
        tmp.close()
        tmp_path = tmp.name

        _register_temp(tmp_path)

        @after_this_request
        def cleanup(response):
            def _delete():
                try:
                    os.remove(tmp_path)
                    with _lock:
                        _temp_files.discard(tmp_path)
                except:
                    pass
            threading.Thread(target=_delete, daemon=True).start()
            return response

        return send_file(tmp_path, mimetype="audio/mpeg")

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port)
