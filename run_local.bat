@echo off
if not exist .venv\Scripts\python.exe (
  echo Create the virtual environment first: py -m venv .venv
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m streamlit run journal.py --server.address 127.0.0.1 --server.port 8501
