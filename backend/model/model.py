import os
import re
import numpy as np
import pickle
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import tensorflow as tf
from firebase_admin import storage
from tensorflow.keras.applications import ResNet50
from tensorflow.keras.applications.resnet50 import preprocess_input
from tensorflow.keras.preprocessing import image
from tensorflow.keras.models import Model

# load model once
base_model = ResNet50(weights="imagenet", include_top=False)
model_avg = Model(inputs=base_model.input, outputs=tf.keras.layers.GlobalAveragePooling2D()(base_model.output))
model_max = Model(inputs=base_model.input, outputs=tf.keras.layers.GlobalMaxPooling2D()(base_model.output))

# Warm up the models
dummy_input = np.zeros((1, 224, 224, 3), dtype=np.float32)
_ = model_avg.predict(dummy_input)
_ = model_max.predict(dummy_input)

# feature extractor
def extract_ft(img_path):
    img = image.load_img(img_path, target_size=(224, 224))
    img_arr = image.img_to_array(img)
    img_arr = np.expand_dims(img_arr, axis=0)
    img_arr = preprocess_input(img_arr)
    avg_ft = model_avg.predict(img_arr, verbose=0).flatten()
    max_ft = model_max.predict(img_arr, verbose=0).flatten()
    return np.concatenate((avg_ft, max_ft))

# normalize item names
def normalize_item_name(name):
    return re.sub(r'\s+(GS|W|PS|TD|Infant)\s*$', '', name, flags=re.IGNORECASE).strip()

# metadata sender
def get_metadata(path, sneaker_df):
    folder_name = os.path.basename(os.path.dirname(path))
    match = sneaker_df[sneaker_df['img_path'].str.contains(folder_name, regex=False)]

    item_name = match['item'].values[0] if not match.empty else "Unknown"
    price = match['currentLastSale'].values[0] if not match.empty else None
    release = match['release'].values[0] if not match.empty else None
    url = f"https://stockx.com/{match['slug'].values[0]}" if 'slug' in match.columns and not match.empty else None

    return {
        "item_name": item_name,
        "price": price,
        "release": release,
        "url": url
    }

# load serialized data
def load_data():
    try:
        bucket = storage.bucket()
        blob = bucket.blob('sneak_ft.pkl')
        pkl_bytes = blob.download_as_bytes()
        sneak_ft = pickle.loads(pkl_bytes)
        print("Successfully loaded sneak_ft.pkl from Firebase.")
    except Exception as e:
        print(f"Error loading sneak_ft.pkl from Firebase: {e}")
        return None, None, None

    try:
        sneaker_df = pd.read_csv("../data/complete_snkz_final.csv")
    except FileNotFoundError:
        print("Error: complete_snkz_final.csv not found locally.")
        return None, None, None

    # Flatten feature dict
    flat_ft = {}
    for folder, imgs in sneak_ft.items():
        for img_path, ft in imgs.items():
            flat_ft[img_path] = ft

    # Map folder to brand
    brand_map = {}
    for _, row in sneaker_df.iterrows():
        folder = os.path.basename(row["img_path"])
        brand_map[folder] = row["brand"]

    return flat_ft, brand_map, sneaker_df

# --- Identify sneaker ---
def identify_sneaker(input_img_path, flat_ft, sneaker_df, threshold=0.93):
    input_ft = extract_ft(input_img_path).reshape(1, -1)

    for path, db_ft in flat_ft.items():
        sim = cosine_similarity(input_ft, db_ft.reshape(1, -1))[0][0]
        if sim >= threshold:
            meta = get_metadata(path, sneaker_df)
            return {
                "match": True,
                "name": meta["item_name"],
                "similarity": float(sim),
                "price": meta["price"],
                "release": meta["release"],
                "url": meta["url"]
            }

    return {
        "match": False
    }

# different brand recs
def recommend_diff_brand(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=3):
    input_ft = extract_ft(input_img_path).reshape(1, -1)

    # vectorized similarity
    all_paths = list(flat_ft.keys())
    all_vectors = np.array([flat_ft[p] for p in all_paths])
    similarities = cosine_similarity(input_ft, all_vectors).flatten()
    similarity_dict = dict(zip(all_paths, similarities))

    # Step 1: find the closest image in the DB
    sorted_all = sorted(similarity_dict.items(), key=lambda x: x[1], reverse=True)
    closest_path = sorted_all[0][0]
    closest_folder = os.path.basename(os.path.dirname(closest_path))
    excluded_brand = brand_map.get(closest_folder)

    # Step 2: filter by different brand & keep best from each model
    model_top_scores = {}
    for path in all_paths:
        folder = os.path.basename(os.path.dirname(path))
        brand = brand_map.get(folder)
        if brand != excluded_brand:
            sim = similarity_dict[path]
            if folder not in model_top_scores or sim > model_top_scores[folder][2]:
                model_top_scores[folder] = (path, brand, sim)

    # Step 3: filter duplicates by normalized item name
    seen_names = set()
    results = []

    for path, brand, score in sorted(model_top_scores.values(), key=lambda x: x[2], reverse=True):
        meta = get_metadata(path, sneaker_df)
        norm_name = normalize_item_name(meta["item_name"])
        if norm_name in seen_names:
            continue
        seen_names.add(norm_name)
        
        try:
            model_dir = os.path.dirname(path)
            first_img = os.path.join(model_dir, "img01.jpg")
            
            start_index = first_img.rfind("360-images")
            blob_path = first_img[start_index:]
            blob_path = blob_path.replace("\\", "/")
            
            blob = bucket.blob(blob_path)
            img_url = blob.public_url
        except Exception as e:
            print(f"Could not generate URL for {first_img}: {e}")
            img_url = ""
        
        results.append({
            'name': meta["item_name"],
            'brand': brand,
            'image': img_url,
            'score': float(score),
            'price': meta["price"],
            'release': meta["release"],
            'url': meta["url"]
        })

        if len(results) >= top_n:
            break

    return results

# input img detection + recommendation
def analyze_sneaker(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=3, threshold=0.93):
    match_result = identify_sneaker(input_img_path, flat_ft, sneaker_df, threshold=threshold)
    match_info = match_result if match_result["match"] else None

    recs = recommend_diff_brand(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=top_n)

    return {
        "match": match_info,
        "recommendations": recs
    }
