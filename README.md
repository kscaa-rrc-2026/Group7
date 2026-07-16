# MSME Cash Flow Projection App

Local browser-based cash-flow forecasting application for MSMEs, built with Python and Streamlit.

## Current Step

This repository currently contains the initial scaffold requested in Step 1:

- Complete folder structure
- `requirements.txt`
- `database.py`
- `models.py`
- `app.py`
- This `README.md`

## Project Structure

```text
.
|-- app.py
|-- database.py
|-- models.py
|-- requirements.txt
|-- README.md
|-- data/
|-- docs/
|-- exports/
|-- msme_cashflow_app/
|   |-- __init__.py
|   |-- actions/
|   |-- assumptions/
|   |-- db/
|   |-- forecast/
|   |-- imports/
|   |-- pages/
|   |-- reporting/
|   |-- scenarios/
|   |-- simulator/
|   |-- stats/
|   |-- ui/
|   |-- utils/
|   `-- validation/
`-- tests/
    |-- fixtures/
    |-- integration/
    `-- unit/
```

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
streamlit run app.py
```

## Build Executable

```powershell
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File .\packaging\build_exe.ps1
```

Executable output:

```text
dist_build\MSMECashFlowProjectionApp\MSMECashFlowProjectionApp.exe
```

## Notes

- The database defaults to `data/msme_cashflow.db`.
- The database URL can be overridden with `MSME_CASHFLOW_DATABASE_URL`.
- Financial logic is intentionally not placed in the Streamlit layer.
- Forecasting, validation, imports and tests are scaffolded as separate modules for the next steps.
