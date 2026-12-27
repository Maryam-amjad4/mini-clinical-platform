# Mini Clinical Data Platform

Turns four raw patient CSV files into one clean, private dataset, and answers count questions without showing a patient.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python and everything else.

```
uv run clinical run --data path/to/coherent-clinical-data-csv --out out
```

This works on any folder with the same four files and columns. The data itself is not in this repo.

| Then | Command |
|---|---|
| Answer the research question | `uv run clinical answer --out out` |
| Run the bad input tests | `uv run clinical attack --out out` |
| Open the query page at http://127.0.0.1:8000 | `uv run clinical serve --out out` |

Run `attack` before `serve` to see the bad input results on the page.

### In the browser, with nothing installed

1. On GitHub, choose **Code > Codespaces > Create codespace on main**.
2. Drag the data zip into the file list on the left.
3. In the terminal, run `bash scripts/online.sh`.

It runs the pipeline, every check and the bad input tests, then opens the query page. Only you can see that page unless you change its visibility.

### With pip

Without uv, use Python 3.12 and pip:

```
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -e .
clinical run --data path/to/coherent-clinical-data-csv --out out
```

After that, the other commands work without `uv run` in front.

## Check it

| Check | Command |
|---|---|
| All tests, also run on Linux, Windows and macOS at every push | `uv run pytest` |
| Recount from the raw files with separate code | `uv run python scripts/verify_answer.py --data <folder> --out out` |
| Search the output for original names, addresses and IDs | `uv run python scripts/leak_scan.py --data <folder> --out out` |

## How it works

1. **Load** all four files and remove exact repeats.
2. **Check** every row. Rejected and changed rows are logged with a reason.
3. **Standardise** dates, units and drug names.
4. **Protect** patients: made-up IDs from a secret key, and all of a patient's dates shifted by the same number of days. Ages are worked out before the shift, because leap years could otherwise move a birthday by a day.
5. **Answer** count questions. Every answer passes through the guard below.

## When a count is refused

- It covers fewer than 10 patients. Zero gets the same reply as nine.
- It differs from an earlier answer by 1 to 9 patients. Subtracting the two could describe a handful of people.

The total number of patients and the research question count as already public, so exploring can never block the main answer.

**Limits.** The guard compares pairs of answers, not every combination of three or more. A refusal is itself a small hint. Deleting `out/private/query_history.sqlite` resets the history, so only the data owner should have access to that folder.

## Where things are

| Path | What it does |
|---|---|
| `src/clinical/ingest.py` | Loads the four files |
| `src/clinical/normalize.py` | Checks and cleans every row, and logs what changed |
| `src/clinical/privacy.py` | Made-up IDs and date shifting |
| `src/clinical/pipeline.py` | Runs the steps in order |
| `src/clinical/query.py` | Questions and counting |
| `src/clinical/guard.py` | Decides whether a count can be released |
| `src/clinical/api.py` | Local web service |
| `src/clinical/bad_inputs.py` | Bad input tests |
| `web/` | React page. `web/dist` is prebuilt, so Node is only needed to change it |
| `out/private/` | Secret key and query history. Never share this folder |

`web/public/results.json` holds the totals shown on the public page. `scripts/export_results.py` writes it after a run. The pipeline and the tests never read it.

Unit rules are in `src/clinical/units.json` and generic drug names in `src/clinical/drug_names.json`, so either can be changed without touching code.

To change the research question, edit the values of `RESEARCH_QUESTION` in `src/clinical/query.py`.

Data: Coherent Data Set, MITRE, CC BY 4.0. All patients are synthetic.
