import os
import time
import json
from datetime import datetime

import firebase_admin
from firebase_admin import credentials, storage
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename

from model.model import load_data, analyze_sneaker


# ---------------------------------------------------------
# Environment & Firebase Initialization
# ---------------------------------------------------------
load_dotenv()

service_acc_path = os.environ.get("FIREBASE_SERVICE_ACCOUNT_KEY")
bucket_name = os.environ.get("FIREBASE_STORAGE_BUCKET")

if not service_acc_path or not os.path.exists(service_acc_path):
    raise FileNotFoundError(
        f"Firebase service account key not found. Expected at: {service_acc_path}"
    )

cred = credentials.Certificate(service_acc_path)
firebase_admin.initialize_app(cred, {
    'storageBucket': bucket_name
})
bucket = storage.bucket()


# ---------------------------------------------------------
# Flask App Setup
# ---------------------------------------------------------
app = Flask(__name__)
app.url_map.strict_slashes = False

CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}})

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, '..', 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

LOG_FILE = os.path.join(BASE_DIR, "results.json")


# ---------------------------------------------------------
# Load model data
# ---------------------------------------------------------
flat_ft, brand_map, sneaker_df = load_data()


# ---------------------------------------------------------
# Helper: append a result to results.json
# ---------------------------------------------------------
def log_result(entry):
    try:
        if not os.path.exists(LOG_FILE):
            with open(LOG_FILE, "w") as f:
                json.dump([entry], f, indent=4)
            return

        with open(LOG_FILE, "r") as f:
            data = json.load(f)

        data.append(entry)

        with open(LOG_FILE, "w") as f:
            json.dump(data, f, indent=4)

    except Exception as e:
        print("Logging failed:", e)


# ---------------------------------------------------------
# API Endpoint: Sneaker Recommendation
# ---------------------------------------------------------
@app.route('/api/recommend', methods=['POST'])
def api_recommend():

    if 'image' not in request.files:
        return jsonify({"error": "No image provided"}), 400

    img_file = request.files['image']
    if img_file.filename == '':
        return jsonify({"error": "Empty filename"}), 400

    # Get budget from form data (optional)
    budget = request.form.get('budget', type=float)

    filename = secure_filename(img_file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    img_file.save(filepath)

    try:
        start = time.time()

        result = analyze_sneaker(
            filepath, 
            flat_ft, 
            brand_map, 
            sneaker_df, 
            bucket, 
            top_n=3,
            budget=budget  # Pass budget to analyzer
        )

        processing_time = time.time() - start

        log_result({
            # "timestamp": datetime.utcnow().isoformat() + "Z",
            # "filename": filename,
            "budget": budget,
            "processing_time": processing_time,
            "match": result.get("match"),
            "recommendations": result.get("recommendations", [])
        })

        return jsonify({
            "match": result.get("match"),
            "recommendations": result.get("recommendations", []),
            "processing_time": processing_time,
            "budget_applied": budget is not None
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------
# Health Check
# ---------------------------------------------------------
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "Sneaker API running"})


# ---------------------------------------------------------
# Run App
# ---------------------------------------------------------
if __name__ == '__main__':
    # host="0.0.0.0" ensures Vite frontend can reach it
    app.run(debug=True, host="0.0.0.0", port=5000)