# for local run with full data
# first, build image for correct platform
# second, ensure corresponding IMG_NAME and VERSION env vars are exported
LOCAL_DATA_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))../muktalib-v2-data)
LOCAL_PDF_PATH = $(shell realpath $(dir $(lastword $(MAKEFILE_LIST)))..//KSTS_files)
# third, export LOCAL_DATA_PATH env (only if different from above)

run:
	docker run \
	  --rm \
	  -it \
	  -p 5050:5050 \
	  -v $(LOCAL_DATA_PATH):/app/static/data \
	  muktabodha/mb-v2-app:$(VERSION)