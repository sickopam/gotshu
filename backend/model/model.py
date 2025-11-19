import os
import re
import numpy as np
import pickle
import pandas as pd
import time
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
    LOCAL_CACHE = "sneak_ft_local.pkl"

    # If exists locally, load it fast
    if os.path.exists(LOCAL_CACHE):
        with open(LOCAL_CACHE, "rb") as f:
            sneak_ft = pickle.load(f)
        print("Loaded sneakt_ft.pkl from local cache.")
    else:
        # ONLY download once
        print("Downloading sneak_ft.pkl from Firebase…")
        bucket = storage.bucket()
        blob = bucket.blob('sneak_ft.pkl')
        pkl_bytes = blob.download_as_bytes()

        with open(LOCAL_CACHE, "wb") as f:
            f.write(pkl_bytes)

        sneak_ft = pickle.loads(pkl_bytes)
        print("Downloaded + Cached sneak_ft.pkl.")

    try:
        sneaker_df = pd.read_csv("./dataset/complete_snkz_final.csv")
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
def identify_sneaker(input_img_path, flat_ft, sneaker_df, threshold=0.93, budget=None):
    """
    Identify if input sneaker matches any sneaker in the database.
    NOTE: Budget does NOT filter the identified sneaker - only recommendations are filtered.
    
    Args:
        input_img_path: Path to input image
        flat_ft: Flattened feature dictionary
        sneaker_df: DataFrame with sneaker metadata
        threshold: Minimum similarity score to consider a match (default 0.93)
        budget: Maximum price filter (NOT applied to identification, only to recommendations)
    
    Returns:
        dict with match info if found, or {"match": False} if no match
    """
    input_ft = extract_ft(input_img_path).reshape(1, -1)

    # Iterate through all sneakers in database
    for path, db_ft in flat_ft.items():
        sim = cosine_similarity(input_ft, db_ft.reshape(1, -1))[0][0]
        
        # Check if similarity meets threshold
        if sim >= threshold:
            meta = get_metadata(path, sneaker_df)
            
            # Return first match - budget is NOT applied to identification
            return {
                "match": True,
                "name": meta["item_name"],
                "similarity": float(sim),
                "price": meta["price"],
                "release": meta["release"],
                "url": meta["url"],
                "over_budget": bool(budget is not None and meta["price"] is not None and meta["price"] > budget)
            }

    # No match found
    return {
        "match": False
    }

# different brand recs with budget filter
def recommend_diff_brand(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=3, budget=None):
    """
    Recommend sneakers from different brands based on visual similarity.
    
    Args:
        input_img_path: Path to input image
        flat_ft: Flattened feature dictionary
        brand_map: Mapping of folders to brands
        sneaker_df: DataFrame with sneaker metadata
        bucket: Firebase storage bucket for image URLs
        top_n: Number of recommendations to return
        budget: Maximum price filter (None = no limit)
    
    Returns:
        List of recommendation dicts with name, brand, image, score, price, release, url
    """
    input_ft = extract_ft(input_img_path).reshape(1, -1)

    # Vectorized similarity computation for efficiency
    all_paths = list(flat_ft.keys())
    all_vectors = np.array([flat_ft[p] for p in all_paths])
    similarities = cosine_similarity(input_ft, all_vectors).flatten()
    similarity_dict = dict(zip(all_paths, similarities))

    # Step 1: Find the closest image in the database to determine brand to exclude
    sorted_all = sorted(similarity_dict.items(), key=lambda x: x[1], reverse=True)
    closest_path = sorted_all[0][0]
    closest_folder = os.path.basename(os.path.dirname(closest_path))
    excluded_brand = brand_map.get(closest_folder)

    # Step 2: Filter by different brand & keep best image from each sneaker model
    model_top_scores = {}
    for path in all_paths:
        folder = os.path.basename(os.path.dirname(path))
        brand = brand_map.get(folder)
        
        # Only consider sneakers from different brands
        if brand != excluded_brand:
            sim = similarity_dict[path]
            # Keep only the highest scoring image per sneaker model
            if folder not in model_top_scores or sim > model_top_scores[folder][2]:
                model_top_scores[folder] = (path, brand, sim)

    # Step 3: Remove duplicate sneaker models and apply budget filter
    seen_names = set()
    results = []

    for path, brand, score in sorted(model_top_scores.values(), key=lambda x: x[2], reverse=True):
        meta = get_metadata(path, sneaker_df)
        
        # Apply budget filter
        if budget is not None and meta["price"] is not None:
            if meta["price"] > budget:
                continue  # Skip sneakers over budget
        
        # Remove size variants (GS, W, PS, TD, Infant) from comparison
        norm_name = normalize_item_name(meta["item_name"])
        if norm_name in seen_names:
            continue  # Skip duplicate sneaker models
        seen_names.add(norm_name)
        
        # Generate public URL for the sneaker image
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
        
        # Add recommendation to results
        results.append({
            'name': meta["item_name"],
            'brand': brand,
            'image': img_url,
            'score': float(score),
            'price': meta["price"],
            'release': meta["release"],
            'url': meta["url"]
        })

        # Stop once we have enough recommendations
        if len(results) >= top_n:
            break

    return results

# input img detection + recommendation with budget
def analyze_sneaker(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=3, threshold=0.93, budget=None):
    """
    Analyze sneaker image and return match + recommendations.
    
    Args:
        input_img_path: Path to input image
        flat_ft: Flattened feature dictionary
        brand_map: Mapping of folders to brands
        sneaker_df: DataFrame with sneaker metadata
        bucket: Firebase storage bucket
        top_n: Number of recommendations to return
        threshold: Similarity threshold for matching (default 0.93)
        budget: Maximum price filter (None = no limit)
    
    Returns:
        dict with 'match', 'recommendations', and 'processing_time'
    """
    start_time = time.time()
    
    # Identify if the sneaker matches any in database (with budget filter)
    match_result = identify_sneaker(input_img_path, flat_ft, sneaker_df, threshold=threshold, budget=budget)
    match_info = match_result if match_result["match"] else None

    # Get recommendations from different brands (with budget filter)
    recs = recommend_diff_brand(input_img_path, flat_ft, brand_map, sneaker_df, bucket, top_n=top_n, budget=budget)
    
    end_time = time.time()
    total_time = end_time - start_time
    
    return {
        "match": match_info,
        "recommendations": recs,
        "processing_time": total_time,
        "budget_applied": budget is not None
    }