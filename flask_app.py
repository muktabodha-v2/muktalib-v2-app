import logging
import os
import time
from typing import Dict

from flask import Flask, request, send_file, render_template

from utils import (
    find_app_version, find_data_version,
    get_geolocation, log_download,
    load_metadata, get_custom_metadata_subset, get_normalized_filename,
)

STATIC_FILES_URL = 'static/data/text_data'
FULL_METADATA: Dict = load_metadata()
CUSTOM_METADATA = get_custom_metadata_subset(FULL_METADATA)
APP_VERSION = find_app_version()
DATA_VERSION = find_data_version()

app = Flask(__name__)

# Configure logging
logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

@app.route(f'/{STATIC_FILES_URL}/combined/<scheme>/<filename>')
@app.route(f'/{STATIC_FILES_URL}/<filename>', defaults={'scheme': None})
def serve_file(filename, scheme):
    """
    Watches for requests from {STATIC_FILES_URL} and logs download details.

    :param filename: either a .htm or .zip filename
    :return: appropriate send_file (render .htm in-browser, download .zip)
    """
    start_time = time.time()
    client_ip = request.remote_addr
    filepath_infix = f"combined/{scheme}/" if filename.endswith(".htm") else ""
    normalized_filename = get_normalized_filename(filename)
    file_path = f"{STATIC_FILES_URL}/{filepath_infix}{normalized_filename}"

    if not os.path.exists(file_path):
        logging.error(f"File not found: {normalized_filename}")
        return "File not found", 404

    file_size = os.path.getsize(file_path)
    country, region, city = get_geolocation(client_ip)
    processing_time = time.time() - start_time

    log_download(normalized_filename, client_ip, country, region, city, file_size, processing_time)
    logging.info(f"Served {normalized_filename} (size {file_size}) to {client_ip} in {processing_time:.2f} seconds")

    as_attachment_flag = True if normalized_filename.endswith(".zip") else False
    return send_file(file_path, as_attachment=as_attachment_flag)


@app.route("/")
def index():
    return render_template(
        "index.html",
        static_files_url=STATIC_FILES_URL,
        file_data=CUSTOM_METADATA,
        app_version=APP_VERSION,
        data_version=DATA_VERSION,
    )


if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)
