import os
import time
import json
import logging
import requests
from flask import Flask, request, send_file, render_template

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

FILES_DIR = "combined"
@app.route(f'/{FILES_DIR}/<filename>')
def serve_file(filename):
    start_time = time.time()
    client_ip = request.remote_addr
    file_path = get_file_path(filename)

    if not file_exists(file_path):
        logging.error(f"File not found: {filename}")
        return "File not found", 404

    file_size = get_file_size(file_path)
    country, region, city = get_geolocation(client_ip)
    processing_time = time.time() - start_time

    log_download(filename, client_ip, country, region, city, file_size, processing_time)
    logging.info(f"Served {filename} to {client_ip} in {processing_time:.2f} seconds")

    return send_file(file_path, as_attachment=True)

def get_file_path(filename):
    return f'files/{filename}'

def file_exists(file_path):
    return os.path.exists(file_path)

def get_file_size(file_path):
    return os.path.getsize(file_path)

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


STATIC_FILES_URL = "https://tylergneill.github.io/muktabodha-v2-poc-data/combined/"

def load_file_list(file_path="file_list.txt"):
    with open(file_path, "r") as f:
        return [line.strip() for line in f if line.strip()]  # Strips whitespace and skips empty lines

TEXT_FILES = load_file_list()

@app.route("/")
def home():
    # Generate full URLs for each file
    file_links = {filename: f"{STATIC_FILES_URL}{filename}" for filename in TEXT_FILES}
    return render_template("home.html", file_links=file_links)

if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)
