from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from model.model import load_data, analyze_sneaker

# cors config
app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}}, 
     supports_credentials=True,
     methods=["GET", "POST", "OPTIONS"],
     allow_headers=["Content-Type"])

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, '..', 'static', 'uploads')
REACT_BUILD_DIR = os.path.join(BASE_DIR, '..', 'frontend', 'dist')
IMAGE_FOLDER = os.path.abspath(os.path.join(BASE_DIR, '..', '360-images'))

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# load model data once
flat_ft, brand_map, sneaker_df = load_data()


# api endpoint
@app.route('/api/recommend', methods=['POST'])
def api_recommend():
    print("Request received at /api/recommend")

    if 'image' not in request.files:
        return jsonify({"error": "No image provided"}), 400

    img_file = request.files['image']
    if img_file.filename == '':
        return jsonify({"error": "Empty filename"}), 400

    filename = secure_filename(img_file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    img_file.save(filepath)

    try:
        result = analyze_sneaker(filepath, flat_ft, brand_map, sneaker_df, top_n=3)
        print(result)
        return jsonify({
            "input_image": f"/{filepath}",
            "match": result["match"],
            "recommendations": result["recommendations"]
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# fetch image from 360-images
@app.route('/images/<path:filename>')
def serve_sneaker_image(filename):
    full_path = os.path.join(IMAGE_FOLDER, filename)
    print("Resolved path:", full_path)

    if not os.path.exists(full_path):
        return jsonify({"error": "Image not found"}), 404

    try:
        return send_file(full_path, mimetype="image/jpeg")
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@app.route('/test-image-direct')
def test_image_direct():
    full_path = os.path.abspath(os.path.join(BASE_DIR, 'static', 'test', 'img.jpg'))
    print("Full path:", full_path)

    if not os.path.exists(full_path):
        return "File not found", 404

    return send_file(full_path, mimetype="image/jpeg")

@app.route('/api/health')
def health():
    return jsonify({"status": "Sneaker recommender API is running."})

# for frontend production
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react_app(path):
    full_path = os.path.join(REACT_BUILD_DIR, path)
    if os.path.isfile(full_path):
        return send_from_directory(REACT_BUILD_DIR, path)
    return send_from_directory(REACT_BUILD_DIR, 'index.html')


if __name__ == '__main__':
    app.run(debug=True, port=5000)
