LOCAL_DATA_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../muktalib-v2-data)
LOCAL_PDF_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../KSTS_files)
# (or export LOCAL_DATA_PATH and LOCAL_PDF_PATH env vars if different from above)

# for temporary local builds with full data
# to use: docker build . -t muktalib-v2:debug && make run
run:
	docker build . -f Dockerfile.dev -t muktalib-v2:debug
	docker run \
	  --rm \
	  -it \
	  -p 5052:5052 \
	  -v $(LOCAL_DATA_PATH):/app/static/data/text_data \
	  -v $(LOCAL_PDF_PATH):/app/static/data/PDFs/KSTS \
	  --name muktalib-v2-dev \
	  muktalib-v2:debug


# for official stg and prod builds uploaded to Docker Hub
# to use: VERSION={version} make run-official
run-official:
	docker run \
	  --rm \
	  -it \
	  -p 5050:5050 \
	  -v $(LOCAL_DATA_PATH):/app/static/data/text_data \
	  -v $(LOCAL_PDF_PATH):/app/static/data/PDFs/KSTS \
	  muktabodha/mb-v2-app:$(VERSION)

# serve-lan: run the dev server where other devices can reach it (a phone on the
# same Wi-Fi, or a Parallels VM), and print the addresses to open there.
# It listens on every interface, so the interactive debugger is off: anyone on
# the network could otherwise run code through it. Reload on save stays on
# (FLASK_DEBUG=1 is needed for templates to reload too).
# Like launch.sh, it serves the dummy data in static/data.
# macOS may ask once whether Python may accept incoming connections: allow it.
LAN_PORT ?= 5052
serve-lan:
	@echo "Open on a phone (same Wi-Fi):  http://$$(ipconfig getifaddr en0 || ipconfig getifaddr en1):$(LAN_PORT)/"
	@echo "Open in a Parallels VM:        http://10.211.55.2:$(LAN_PORT)/"
	FLASK_APP=flask_app.py FLASK_DEBUG=1 python -m flask run --host=0.0.0.0 --port=$(LAN_PORT) --reload --no-debugger

free-server-port:
	kill $$(lsof -ti tcp:5052)