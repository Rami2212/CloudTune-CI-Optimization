# CloudTune — CI Optimization Using RAG and LLMs

CloudTune is a research project that aims to reduce continuous integration (CI) execution time using repository-aware optimization, retrieval-augmented generation (RAG), and large language models (LLMs), while preserving required CI checks.

## Research workflow

```mermaid
flowchart TD
    A[Literature-derived CI patterns] --> C[Build RAG dataset]
    A --> B[Repository CI experiments]
    B -->|Qualifying results| C
    A --> S[Controlled scenario experiments]
    C --> D[BGE-M3 embeddings]
    D --> E[Supabase vector database]
    E --> F[RAG-based CI optimization and evaluation]
    F --> G[Evaluation results]
```

Controlled synthetic scenarios provide separate mechanism-level evidence and are excluded from the empirical RAG corpus.

## Requirements

- Python 3.11+
- Git and a GitHub account with appropriate repository and Actions permissions
- OpenRouter API key
- Supabase project
- Optional: GPU for embeddings and `actionlint` for workflow validation

## Setup

Run the following commands from the repository root. The examples assume these scripts are in `scripts/experiments/`. Adjust the path to match your checkout.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux Bash**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Install dependencies (both terminals)**

```bash
python -m pip install PyYAML
python -m pip install -r requirements-rag.txt
```

If the requirements file is unavailable, install the direct RAG dependencies:

```bash
python -m pip install sentence-transformers huggingface-hub torch "psycopg[binary]"
```

## Environment variables

Create a `.env` file in the repository root:

```dotenv
GITHUB_USERNAME=your-github-username
GITHUB_TOKEN=your-github-token

OPENROUTER_API_KEY=your-openrouter-key
OPENROUTER_MODEL=recursive/flint-v1.0:free
OPENROUTER_MAX_TOKENS=24000

SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_SECRET_KEY=your-supabase-secret-key
```

Use an available OpenRouter model ending in `:free`. Never commit the `.env` file.

## 1. Run CI pattern experiments

Preview and run candidate repositories using the default candidate dataset.

```bash
python scripts/experiments/run_pattern_batch.py --list
python scripts/experiments/run_pattern_batch.py --start-at 1 --limit 10
```

The batch runs three baseline measurements, generates a selected-pattern optimization and runs three optimized measurements if validation succeeds. It attempts to collect two successful repository examples per pattern.

To run a single experiment with an existing fork and experiment configuration:

```bash
python scripts/experiments/run_ci_experiment.py run --config experiments/example.json
```

The configuration must specify a real fork, workflow, pattern, required jobs and optimizer. See the original configuration files in the full repository.

**Important:** Batch execution can create forks, enable GitHub Actions, modify fork workflows and delete forks created by that batch. Use dedicated research forks.

## 2. Run controlled scenarios

```bash
python scripts/experiments/run_scenario_batch.py --list
python scripts/experiments/run_scenario_batch.py --pattern P-LIT-CHANGE-FILTER
python scripts/experiments/run_new_scenario_batch.py --list
python scripts/experiments/run_new_scenario_batch.py --pattern P-LIT-BAZEL-PARALLEL
```

The full scenario runner supports 20 patterns, including 16 synthetic policy replays. The new-scenario runner supports the latest ten replay patterns. Synthetic results demonstrate controlled mechanisms, not real repository speedups.

## 3. Build the RAG dataset

```bash
python scripts/experiments/build_rag_dataset.py
```

The builder combines reviewed literature patterns and qualifying non-synthetic experiment examples.

Generated files in `research-data/rag/`:

- `rag_dataset.jsonl`
- `rag_dataset.json`
- `rag_dataset_manifest.json`

## 4. Populate the Supabase vector database

Apply the migration `supabase/migrations/202610310001_cloudtune_rag.sql` in the Supabase SQL Editor.

```bash
python scripts/experiments/embed_rag_supabase.py --check-connection
python scripts/experiments/embed_rag_supabase.py
```

The script uses BAAI/bge-m3 to create 1,024-dimensional embeddings and stores them in Supabase. Unchanged documents are skipped.

Test retrieval:

```bash
python scripts/experiments/embed_rag_supabase.py --query "CI dependency caching" --top-k 5
```

**Google Colab alternative:** Upload the JSONL and Colab script, configure `SUPABASE_URL` and `SUPABASE_SECRET_KEY` in Colab Secrets, and run:

```python
%pip install -q sentence-transformers
%run /content/colab_populate_rag.py
```

## 5. Run held-out cohort evaluation

The cohort controller evaluates repositories in blocks of up to 100 rows, using the separate `evaluation.fork_pipeline` module.

```bash
python scripts/experiments/run_cohort_evaluation.py --list
python scripts/experiments/run_cohort_evaluation.py --start-at 1 --stop-at 100 --preflight-only
python scripts/experiments/run_cohort_evaluation.py --start-at 1 --stop-at 100 --run
```

Merge completed blocks using their actual batch IDs:

```bash
python scripts/experiments/merge_evaluation_results.py --batch-ids eval-cohort-0001-0100 eval-cohort-0101-0200
```

The merged CSV and manifest are stored in `evaluation/results/cohort/published/`.

## Script reference

| Script | Purpose |
| --- | --- |
| run_ci_experiment.py | Run a baseline and optimized CI experiment. |
| run_pattern_batch.py | Execute experiments across candidate repositories. |
| openrouter_optimizer.py | Generate selected-pattern workflow changes using a free LLM. |
| pattern_scope.py | Validate allowed optimization changes. |
| experiment_environment.py | Load environment variables and redact credentials. |
| run_scenario_batch.py | Run all controlled scenario patterns. |
| run_new_scenario_batch.py | Run the ten newest replay patterns. |
| scenario_experiments.py | Execute controlled GitHub Actions fixtures and validate results. |
| scenario_replay.py | Simulate CI mechanisms using deterministic data. |
| build_rag_dataset.py | Build the RAG corpus from patterns and experiments. |
| corpus_io.py | Read JSONL records and calculate hashes. |
| embed_rag_supabase.py | Generate embeddings, populate Supabase and search the corpus. |
| colab_populate_rag.py | Populate Supabase from Google Colab. |
| run_cohort_evaluation.py | Coordinate held-out repository evaluation. |
| batch_selection.py | Validate cohort data and select repository blocks. |
| merge_evaluation_results.py | Merge completed cohort reports. |
| batch_schema.py | Define published cohort CSV columns. |

## Results

| Directory | Contents |
| --- | --- |
| research-data/experiments/ | Real CI measurements, workflow changes and case reports |
| research-data/scenario-experiments/ | Controlled scenario results |
| research-data/batches/ | Saved batch progress and summaries |
| research-data/rag/ | RAG dataset and manifest |
| evaluation/results/cohort/published/ | Merged held-out evaluation results |

Elapsed time saving is calculated as:

```text
Saving (%) = (Baseline median - Optimized median) / Baseline median × 100
```

Positive values indicate improvement; negative values indicate slower CI. Compare only valid, comparable measurements. Synthetic timings and real CI timings should be reported separately.

## Resuming experiments

Repeat the same batch command with the same batch ID to resume saved progress. Use `--rerun` to start fresh attempts for eligible completed or failed rows while retaining previous evidence.

The scripts depend on the original repository's pattern registry, candidate datasets, configuration files, evaluation modules and Supabase migration.
