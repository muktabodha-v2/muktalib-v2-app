import collections
import json
import logging
import os
import requests
import time
from typing import Dict, List

from flask import Flask, request, send_file, render_template
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme='IAST', to_scheme='HK')

STATIC_FILES_URL = 'static/data/text_data'

app = Flask(__name__)

# Configure logging
logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# JSON log file for downloads
DOWNLOAD_LOG_FILE = "downloads.json"
if not os.path.exists(DOWNLOAD_LOG_FILE):
    with open(DOWNLOAD_LOG_FILE, 'w') as f:
        json.dump([], f)

@app.route(f'/{STATIC_FILES_URL}/combined/<filename>')
@app.route(f'/{STATIC_FILES_URL}/<filename>')
def serve_file(filename):
    """
    Watches for requests from {STATIC_FILES_URL} and logs download details.

    :param filename: either a .htm or .zip filename
    :return: appropriate send_file (render .htm in-browser, download .zip)
    """
    start_time = time.time()
    client_ip = request.remote_addr
    filepath_infix = "combined/" if filename.endswith(".htm") else ""
    file_path = f"{STATIC_FILES_URL}/{filepath_infix}{filename}"

    if not os.path.exists(file_path):
        logging.error(f"File not found: {filename}")
        return "File not found", 404

    file_size = os.path.getsize(file_path)
    country, region, city = get_geolocation(client_ip)
    processing_time = time.time() - start_time

    log_download(filename, client_ip, country, region, city, file_size, processing_time)
    logging.info(f"Served {filename} to {client_ip} in {processing_time:.2f} seconds")

    as_attachment_flag = True if filename.endswith(".zip") else False
    return send_file(file_path, as_attachment=as_attachment_flag)

def get_geolocation(ip_address):
    try:
        response = requests.get(f"https://ipinfo.io/{ip_address}/json")
        if response.status_code == 200:
            data = response.json()
            country = data.get("country", "Unknown")
            region = data.get("region", "Unknown")
            city = data.get("city", "Unknown")
        else:
            country, region, city = "Unknown", "Unknown", "Unknown"
    except Exception as e:
        logging.error(f"Geolocation error for IP {ip_address}: {e}")
        country, region, city = "Unknown", "Unknown", "Unknown"
    return country, region, city

def log_download(filename, ip, country, region, city, file_size, processing_time):
    log_entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "filename": filename,
        "ip_address": ip,
        "country": country,
        "region": region,
        "city": city,
        "file_size": file_size,
        "processing_time": processing_time
    }
    try:
        with open(DOWNLOAD_LOG_FILE, 'r+') as f:
            data = json.load(f)
            data.append(log_entry)
            f.seek(0)
            json.dump(data, f, indent=4)
    except Exception as e:
        logging.error(f"Error logging download: {e}")

sanskrit_alphabet = [
    'a', 'ā', 'i', 'ī', 'u', 'ū', 'ṛ', 'ṝ', 'ḷ', 'ḹ', 'e', 'ai', 'o', 'au',
    'k', 'kh', 'g', 'gh', 'ṅ',
    'c', 'ch', 'j', 'jh', 'ñ',
    'ṭ', 'ṭh', 'ḍ', 'ḍh', 'ṇ',
    't', 'th', 'd', 'dh', 'n',
    'p', 'ph', 'b', 'bh', 'm',
    'y', 'r', 'l', 'v',
    'ś', 'ṣ', 's',
    'h',
    'ṃ', 'ḥ'
]

# Create a mapping of each symbol to its position
custom_order = {char: idx for idx, char in enumerate(sanskrit_alphabet)}

# Custom sort function
def custom_sort_key(word):
    word = word.lower()  # Normalize case to lowercase
    return [custom_order.get(word[i:i+2], custom_order.get(word[i], len(sanskrit_alphabet)))
            for i in range(len(word))]

def load_metadata(file_path="static/data/text_data/metadata.json") -> Dict:
    with open(file_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    ordered_metadata = collections.OrderedDict(sorted(metadata.items()))
    return ordered_metadata

def get_author(record):
    if 'Author' in record:
        return record['Author']
    elif 'Commentator' in record:
        return record['Commentator']
    else:
        return "anonymous"

def get_custom_metadata_subset(full_metadata: Dict[str, Dict]) -> List[Dict]:
    """
    :param full_metadata: mapping with unique id (mostly = catalog num) to full record (~18 fields)
    :return: flattened list of dicts with 4 fields
    """
    metadata_subset = []
    for (key, record) in full_metadata.items():
        title = record['Uniform title']
        author = get_author(record)
        cat_num = record['Catalog number']
        title_HK = T.transliterate(title)
        filename = f"{title_HK} - {cat_num}.htm"
        metadata_subset.append({
            'filename': filename,
            'title': title,
            'author': author,
            'catalog_number': cat_num,
        })
    sorted_metadata_subset = sorted(metadata_subset, key=lambda x: custom_sort_key(x['title']))
    return sorted_metadata_subset

FULL_METADATA: Dict = load_metadata()
CUSTOM_METADATA = get_custom_metadata_subset(FULL_METADATA)

@app.route("/")
def index():
    return render_template(
        "index.html",
        static_files_url=STATIC_FILES_URL,
        file_data=CUSTOM_METADATA,
    )

if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)
