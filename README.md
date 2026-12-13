# v2 Muktabodha E-Text Library: Application Repository

The **v2 Muktabodha E-Text Library Application** is a Flask-based web service designed to host and serve the Muktabodha E-Text Library. It provides an interface for browsing, viewing, and downloading Muktabodha's e-texts in multiple transliteration schemes (Devanagari, Harvard-Kyoto, IAST, Velthuis) as well as associated images (e.g., PDFs for the Kashmir Series of Texts and Studies, or KSTS). Each e-text's expandable info also links to scans of its source held elsewhere, such as archive.org.

## Relation to v1 E-Text Library Application

The [v1 site](https://muktalib7.com/DL_CATALOG_ROOT/DL_CATALOG/DL_CATALOG_USER_INTERFACE/dl_user_interface_frameset.htm) is written in PHP and uses a MySQL database for metadata. All data and code is hosted by [InMotion Hosting](https://www.inmotionhosting.com/), with a backup mirror hosted by [IONOS](https://www.ionos.com/).

The v2 site starts with the scraped data of the v1 site and a copy of the [GRETIL web UI](https://gretil.sub.uni-goettingen.de/gretil.html), and it adds a Python/Flask backend and JavaScript front end to implement desired functionalities from scratch. It is hosted on a Digital Ocean Droplet server, which is also capable of serving the PHP-based v1 site.

## Features

- **Flat Browsing:** Presents all e-texts on a single, wide-open page.
- **Dynamic Filtering:** Filters library items by Tradition and Genre. 
- **Transliteration:** Serves texts in DEV, HK, IAST, and VH schemes.
- **On-the-fly Bundling:** Generates ZIP archives of the entire library for a specific scheme upon request.
- **Caching:** In-memory caching for generated ZIP bundles to improve performance.
- **Access Logging:** Tracks downloads and views with geolocation (Country/Region/City) using `ipinfo.io`.

## Prerequisites

- **Python:** 3.11 or higher
- **Docker:** (Optional, for containerized deployment)

## Project Structure

- `flask_app.py`: Main application entry point and route definitions.
- `utils.py`: Helper functions for data loading, geolocation, transliteration logic, and file handling.
- `templates/`: Jinja2 HTML templates.
- `static/`: Static assets (CSS, JS, images).
- `requirements.txt`: Python dependencies.
- `Makefile`: Commands for building and running Docker containers.
- `Dockerfile`: Production Docker image (port 5050, 4 workers).
- `Dockerfile.stg`: Staging image (port 5051, 1 worker) — full app, used for pre-release review.
- `Dockerfile.dev`: Dev image (port 5052, 1 worker) — full app, for local development builds pushed to Docker Hub.
- `Dockerfile.redirect`: Redirect-only image (port 5051) — runs `flask_redirect.py`, displays a "staging is offline" message and auto-redirects to prod after 10 s. Deploy this when staging is shut down so non-technical team members land on an informative page instead of an error.
- `flask_redirect.py`: Minimal Flask app used by `Dockerfile.redirect`. Catches all routes and renders `templates/redirect.html`. The prod URL is configured via the `PROD_URL` env var (default: `https://library.muktabodha.org`).

### Build & push (via `build_and_push_mb` in shared scripts)

```bash
build_and_push_mb              # prod  → Dockerfile
build_and_push_mb --stg        # staging → Dockerfile.stg
build_and_push_mb --dev        # dev    → Dockerfile.dev
build_and_push_mb --redirect   # redirect page → Dockerfile.redirect
```

## Setup & Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd muktalib-v2-app
```

### 2. Install Dependencies

It is recommended to use a virtual environment.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Data Dependency

This application requires the complete text corpus and PDF files in order to fully function. The former is housed in a separate repository (`muktalib-v2-data`), while the latter are hosted locally (TODO: serve these instead from LibNova backup). The `Makefile` indicates how to mount paths to the appropriate locations (`static/data/text_data`, `static/data/PDFs`) at runtime.

### Local Development Setup

### Option A: Local Flask Server

Once dependencies are installed and data is linked, the app may be run locally without full data for limited development purposes. In this case, the dummy data in `static/data` is used.

```bash
./launch.sh
```

The app will be available at `http://localhost:5052`.

### Option B: Docker

The `Makefile` simplifies running the app with Docker by automatically mounting the sibling data directories.

**Prerequisite:** Ensure `muktalib-v2-data` and `KSTS_files` exist in the parent directory relative to this project, e.g.:

```text
muktalib-v2/
├── KSTS_files
├── muktalib-v2-app
├── muktalib-v2-data   
├── muktalib-v2-video     (optional: muktabodha-tour.mp4 for the About page)
```

Then build and run the development container:

```bash
make run
```

This command:
1. Builds the image using `Dockerfile.dev`.
2. Mounts `../muktalib-v2-data` to `/app/static/data/text_data`.
3. Mounts `../KSTS_files` to `/app/static/data/PDFs/KSTS`.
4. Mounts `../muktalib-v2-video` to `/app/static/data/video` (the About page's video tour; the section is hidden if `muktabodha-tour.mp4` isn't there).
5. Exposes the app on port `5052`.

## Deployment

The production image is built using the standard `Dockerfile`.

```bash
docker build -t muktabodha/mb-v2-app:VERSION .
```

## Logging

Logs are written to `logging/app.log` (application logs) and `logging/downloads.json` (structured download stats).

## Client-side Storage

The main index page (`templates/index.html`) persists a couple of user preferences in the
browser's `localStorage` (not cookies, not session-only) so they survive across visits:

| Key | Values | Purpose |
|-----|--------|---------|
| `displayScheme` | `IAST` \| `DEV` \| `HK` \| `VH` | Selected transliteration scheme (`#scheme-select`). Defaults to `IAST` if unset. |
| `descriptionOpen` | `'true'` \| `'false'` | Whether the Introduction/description panel is expanded. Unset (first visit) defaults to expanded. |

Both are read/written directly via `localStorage.getItem`/`setItem` in `templates/index.html`;
there is no server-side persistence of these preferences.