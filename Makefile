.PHONY: setup all validate test
setup:
	pip install -r requirements-dev.txt
	python -m nusakh fetch
	pre-commit install
all:
	python -m nusakh all
validate:
	python -m nusakh validate
test:
	python -m unittest discover -s tests
