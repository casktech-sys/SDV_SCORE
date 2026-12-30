PY ?= python3

.PHONY: test run baseline

test:
	$(PY) -m unittest discover -s tests -v

run:
	bash pipeline.sh

baseline:
	$(PY) normalize.py ../lola-iceoryx2/results-20261218 --out baseline/wsl2-x86_64/baseline-20261218.json --run-id baseline-20261218
