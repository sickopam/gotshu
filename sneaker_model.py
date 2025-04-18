import os
import numpy as np
import pickle
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import tensorflow as tf
from tensorflow.keras.applications import ResNet50
from tensorflow.keras.applications.resnet50 import preprocess_input
from tensorflow.keras.preprocessing import image
from tensorflow.keras.models import Model
import matplotlib.pyplot as plt
import cv2

# Load metadata
sneaker_df = pd.read_csv("data/complete_snkz_final.csv")

# Load precomputed features
with open("sneak_ft.pkl", "rb") as f:
    sneak_ft = pickle.load(f)

# Flatten feature dictionary
flat_ft = {}
for folder, imgs in sneak_ft.items():
    for img_path, ft in imgs.items():
        flat_ft[img_path] = ft

# Map folders to brands and item names
brand_map = {os.path.basename(row["img_path"]): row["brand"] for _, row in sneaker_df.iterrows()}
item_map = {os.path.basename(row["img_path"]): row["item"] for _, row in sneaker_df.iterrows()}

# Load ResNet50 base model and define average and max pooling models
base_model = ResNet50(weights="imagenet", include_top=False)
model_avg = Model(inputs=base_model.input, outputs=tf.keras.layers.GlobalAveragePooling2D()(base_model.output))
model_max = Model(inputs=base_model.input, outputs=tf.keras.layers.GlobalMaxPooling2D()(base_model.output))

# Feature extraction function
def extract_ft(img_path):
    img = image.load_img(img_path, target_size=(224, 224))
    img_arr = image.img_to_array(img)
    img_arr = np.expand_dims(img_arr, axis=0)
    img_arr = preprocess_input(img_arr)
    avg_ft = model_avg.predict(img_arr).flatten()
    max_ft = model_max.predict(img_arr).flatten()
    return np.concatenate((avg_ft, max_ft))

# Recommend visually similar sneakers from different brands
def recommend_diff_brand(input_img_path, top_n=3):
    input_ft = extract_ft(input_img_path).reshape(1, -1)
    
    similarities = []
    for path, ft in flat_ft.items():
        sim = cosine_similarity(input_ft, ft.reshape(1, -1))[0][0]
        similarities.append((path, sim))
    
    similarities.sort(key=lambda x: x[1], reverse=True)
    closest_path = similarities[0][0]
    excluded_folder = os.path.basename(os.path.dirname(closest_path))
    excluded_brand = brand_map.get(excluded_folder)

    model_top_scores = {}
    for path, ft in flat_ft.items():
        folder = os.path.basename(os.path.dirname(path))
        brand = brand_map.get(folder)
        if brand != excluded_brand:
            sim = cosine_similarity(input_ft, ft.reshape(1, -1))[0][0]
            if folder not in model_top_scores or sim > model_top_scores[folder][2]:
                model_top_scores[folder] = (path, brand, sim)

    results = list(model_top_scores.values())
    results.sort(key=lambda x: x[2], reverse=True)
    return results[:top_n]

# Display query sneaker and top-k recommendations
def display_recommendations(input_img_path, top_k=3):
    recommendations = recommend_diff_brand(input_img_path, top_n=top_k)
    q_img = cv2.imread(input_img_path)
    q_img = cv2.cvtColor(q_img, cv2.COLOR_BGR2RGB)

    fig, axes = plt.subplots(2, max(1, top_k), figsize=(15, 8))
    axes[0, 0].imshow(q_img)
    axes[0, 0].set_title("Query Sneaker", fontsize=14)
    axes[0, 0].axis("off")
    for j in range(1, max(1, top_k)):
        axes[0, j].axis("off")

    for i, (img_path, brand, score) in enumerate(recommendations):
        folder_name = os.path.basename(os.path.dirname(img_path))
        item_name = item_map.get(folder_name, "Unknown")
        folder_path = os.path.dirname(img_path)
        img_files = [f for f in os.listdir(folder_path) if f.lower().endswith((".jpg", ".png", ".jpeg", ".webp"))]
        if not img_files:
            continue
        display_img_path = os.path.join(folder_path, img_files[0])
        rec_img = cv2.imread(display_img_path)
        rec_img = cv2.cvtColor(rec_img, cv2.COLOR_BGR2RGB)
        axes[1, i].imshow(rec_img)
        axes[1, i].set_title(f"{brand}\n{item_name}\nSim: {score:.2f}", fontsize=10)
        axes[1, i].axis("off")

    plt.tight_layout()
    plt.show()
