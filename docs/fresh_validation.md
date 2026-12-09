# Fresh-machine validation

This checklist is for a teammate who did not implement the ingestion pipeline.
Complete it on a clean machine or a clean Python environment.

## 1. Clone and environment

```powershell
git clone https://github.com/sofiasampara76/big-data-final-project.git
cd big-data-final-project
uv sync --locked --group dev
```

## 2. Static and test checks

```powershell
uv run ruff check .
uv run pytest -m "not spark"
git diff --check
```

The validation is successful when lint passes and all non-Spark tests pass.

## 3. Local real-data preview

No Databricks credentials are required for this preview:

```powershell
uv run python scripts/build_local_dataset.py --per-year 2000
$env:RESEARCH_LOCAL_DIR = "data/local/local-openalex"
uv run streamlit run app.py
```

Confirm in the app:

- the local release loads;
- topic count/share comparison works;
- ranking cutoffs render;
- network state loads or reports an explicit limitation;
- no OpenAlex/API key is displayed;
- no `.env`, raw data, or Parquet files appear in Git status.

Stop the server with `Ctrl+C`.

## 4. Synthetic UI fallback

Synthetic preview is for UI behavior only and must not be presented as findings:

```powershell
$env:RESEARCH_DEMO = "1"
uv run streamlit run app.py
```

## 5. Optional Spark tests

Use Java 17 or newer:

```powershell
uv sync --locked --group dev --group spark-test
uv run pytest -m spark
```

## 6. Record the result

Add the validator name, operating system, Python version, date, commands,
test result, and any limitation to [progress.md](progress.md).
