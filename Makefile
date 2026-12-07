PYTHON ?= python

.PHONY: ingest process analyze app all

ingest:
	$(PYTHON) -m src.ingestion

process:
	$(PYTHON) -m src.processing

analyze:
	$(PYTHON) -m src.analysis

app:
	streamlit run src/app/main.py

all: ingest process analyze
