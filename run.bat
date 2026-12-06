@echo off
REM ClueCraft launcher for Windows. Start MySQL in XAMPP first.
cd /d %~dp0
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -r requirements.txt
if not exist .env ( copy .env.example .env & echo Created .env - open it and add your GEMINI_API_KEY, then run this file again. & pause & exit /b )
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
