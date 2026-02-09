
from flask import Flask, request, jsonify

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import requests




import sys
sys.path.append("/app")

from models import OCRJob


from ocr import ocr_is_valid_payment_today


# ---------------- DB Setup ----------------
import os

DATABASE_URL = os.environ["DB_URI"]

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

# -----------------------------------------

app = Flask(__name__)

MAX_IMAGE_SIZE = 9 * 1024 * 1024  # 9MB


@app.route("/tasks/ocr", methods=["POST"])
def process_task():

    payload = request.get_json()

    job_id = payload["job_id"]
    image_path = payload["image_path"]

    

    if not image_path:
        return jsonify({"error": "file missing"}), 400


    if not job_id:
        return jsonify({"error": "job_id missing"}), 400

    try:
        response = requests.get(image_path, timeout=10)
        response.raise_for_status()

        content_length = int(response.headers.get("Content-Length", 0))
        if content_length > MAX_IMAGE_SIZE:
            return jsonify({"error": "Image too large (max 9MB). Please send a smaller screenshot"}), 400

        image_bytes = response.content

    except Exception as e:
        return jsonify({"error": "Failed to process image. Please send the screenshot again"}), 400


    db = SessionLocal()
    job = db.get(OCRJob, job_id)

    if not job:
        db.close()
        return jsonify({"error": "job not found"}), 404

    try:
        job.status = "PROCESSING"
        db.commit()

        result = ocr_is_valid_payment_today(image_bytes)

        job.result = result.get("is_valid")
        job.status = "DONE"
        db.commit()

    except Exception:
        job.status = "FAILED"
        db.commit()
        raise

    finally:
        db.close()

    return "", 204


@app.route("/")
def health():
    return "ok", 200