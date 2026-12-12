LOCAL_DATA_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../muktalib-v2-data)
LOCAL_PDF_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../KSTS_files)
LOCAL_VIDEO_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../muktalib-v2-video)
# (or export LOCAL_DATA_PATH, LOCAL_PDF_PATH and LOCAL_VIDEO_PATH env vars if different from above)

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
	  -v $(LOCAL_VIDEO_PATH):/app/static/data/video \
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
	  -v $(LOCAL_VIDEO_PATH):/app/static/data/video \
	  muktabodha/mb-v2-app:$(VERSION)

# serve-lan: `make run`, but first print the addresses where other devices can reach
# it (a phone on the same Wi-Fi, or a Parallels VM). Docker publishes the port on
# every interface.
serve-lan:
	@echo "Open on a phone (same Wi-Fi):  http://$$(ipconfig getifaddr en0 || ipconfig getifaddr en1):5052/"
	@echo "Open in a Parallels VM:        http://10.211.55.2:5052/"
	@$(MAKE) run

free-server-port:
	kill $$(lsof -ti tcp:5052)