# LAN-only development launcher. Do not expose this raw Streamlit port to the public internet.
$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv\Scripts\python.exe")) { Write-Host "Create the virtual environment first: py -m venv .venv"; exit 1 }
& ".venv\Scripts\python.exe" -m streamlit run journal.py --server.address 0.0.0.0 --server.port 8501
