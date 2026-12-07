PYTHON ?= python
PROFILE ?= research-trends
WAREHOUSE_ID ?= 3d8c7f41b04e5c53
FLAGS = --profile $(PROFILE) --var warehouse_id=$(WAREHOUSE_ID)

.PHONY: deploy ingest process analyze app all test lint sample

deploy:
	databricks bundle deploy $(FLAGS)

ingest:
	databricks bundle run research_pipeline $(FLAGS) --only +ingest_works

# Set DATASET_ID to the existing unpublished dataset for these stages.
process:
	databricks bundle run research_pipeline $(FLAGS) --only normalize --params dataset_id=$(DATASET_ID)

analyze:
	databricks bundle run research_pipeline $(FLAGS) --only analyze,validate,publish --params dataset_id=$(DATASET_ID)

app:
	databricks bundle run explorer $(FLAGS)

all:
	databricks bundle run research_pipeline $(FLAGS)

test:
	uv run pytest -m "not spark"

lint:
	uv run ruff check .

sample:
	$(PYTHON) -m src.ingestion.sample --limit 5000
