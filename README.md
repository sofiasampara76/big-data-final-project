# Scientific Research Landscape Explorer

Team Synevir's Track 1 project explores how scientific research topics evolve.
Using publication metadata from OpenAlex, we compare topic growth, relative
prominence, and citation relationships, then present the results in an
interactive research landscape explorer.

The project covers selected Computer Science and machine-learning topics from
2015–2025. Topic selection is configured in `config/config.yaml`; the sample
dataset is intended for development and is not a representative research
sample.

## Quick start

Requirements: Python 3.10+ and Git.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `OPENALEX_MAILTO` in `.env` to a real contact email for the project. An
OpenAlex API key is optional for the included 5,000-work sample; cursor paging
past the first API page requires an active key. If needed, put it in
`OPENALEX_API_KEY` in `.env`. Never commit `.env` or share an API key.

Create a local sample from OpenAlex (this downloads up to 5,000 records):

```powershell
python -m src.ingestion.sample --limit 5000
```

The sample is saved to `data/sample/openalex_works_sample.jsonl.gz`. It is also
included in the repository so teammates can start without making API requests.

The pipeline and Streamlit application are being built. Their planned commands
are:

```powershell
make process
make analyze
make app
```

On Windows without `make`, invoke the corresponding Python module or
`streamlit run src/app/main.py` directly. Commands become runnable as their
modules are implemented.

## Data and API

- **Primary source:** [OpenAlex](https://openalex.org/), an open scholarly
  catalog connecting works, authors, institutions, topics, and references.
- **API documentation:** [Authentication and limits](https://help.openalex.org/api/authentication/)
  and [paging](https://help.openalex.org/api/paging/).
- **Bulk source:** [OpenAlex snapshot](https://help.openalex.org/access/snapshot/).
- **Data contract:** [`docs/data_contract.md`](docs/data_contract.md).
- **Access test and extraction decision:** [`docs/openalex.md`](docs/openalex.md).

The tracked sample is a raw, compressed JSONL export for eight selected
OpenAlex topics in Computer Science: Artificial Intelligence (`S1702`) and
Computer Vision and Pattern Recognition (`S1707`). It is split evenly across
2015–2025 by publication year for pipeline development. The sample is a
deterministic API slice and must not be used to estimate topic trends or
population statistics. OpenAlex records and classifications can change over
time; the retrieval date and limitations are documented with the sample.

## Repository layout

```text
config/                 Project and OpenAlex settings
data/
  sample/               Small, tracked development sample
  raw/                  Generated raw extracts (git-ignored)
  processed/            Generated analysis tables (git-ignored)
docs/                   Data contract, API notes, progress tracker
notebooks/              Exploratory notebooks
src/
  ingestion/             OpenAlex access and sample extraction
  processing/            Cleaning and aggregation
  analysis/              Trend indicators and evaluation
  networks/              Topic graph analysis
  app/                   Streamlit application
tests/                  Automated tests
```

See [`docs/progress.md`](docs/progress.md) for the team checklist. The team
works on `feature/<name>-<task>` branches and merges via pull requests; see
[`CONTRIBUTING.md`](CONTRIBUTING.md).

## AI disclosure

An AI assistant (Copilot SDK in VS Code) was used to scaffold repository
configuration and documentation, draft the data contract, and help implement
and validate the OpenAlex sample extraction. Team members are responsible for
reviewing all generated code and analysis, verifying results, and citing
external data and libraries. Update this disclosure if AI tools are used for
additional work.

## License

This project is released under the [MIT License](LICENSE). OpenAlex data is
provided under the terms described by [OpenAlex](https://openalex.org/).
