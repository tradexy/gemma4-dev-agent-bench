PY ?= python3

.PHONY: setup data unpack inspect validate pack clean

setup:
	bash scripts/setup_kaggle.sh

data:
	bash scripts/download_data.sh

unpack:
	bash scripts/unpack_data.sh

inspect:
	$(PY) scripts/inspect_tasks.py

validate:
	$(PY) scripts/validate_submission.py submission

pack:
	$(PY) scripts/make_submission.py

clean:
	rm -rf dist/submission.zip
