# Executable Packaging

Build the Windows executable bundle from the project root:

```powershell
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File .\packaging\build_exe.ps1
```

Output:

- `dist_build\MSMECashFlowProjectionApp\MSMECashFlowProjectionApp.exe`

The executable launches the Streamlit app directly and stores its SQLite database in `dist_build\MSMECashFlowProjectionApp\data\msme_cashflow.db`.
