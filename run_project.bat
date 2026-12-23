@echo off
rem Starts InterviewAssist for development: containers, API and frontend.
cd /d %~dp0

echo [1/3] Starting MongoDB, Qdrant and MLflow...
docker compose up -d mongo qdrant mlflow
if %errorlevel% neq 0 (
    echo Could not start the containers. Is Docker Desktop running?
    pause
    exit /b 1
)

echo [2/3] Starting the API in a new window...
start "InterviewAssist API" cmd /k "cd interview\backend && .venv\Scripts\activate && uvicorn main:app --reload --port 8000"

echo [3/3] Starting the frontend in a new window...
start "InterviewAssist" cmd /k "cd interview && npm run dev"

echo.
echo App:    http://localhost:5173
echo API:    http://localhost:8000/docs
echo MLflow: http://localhost:5001
echo.
echo No account needed: use "Try as recruiter" on the first page.
pause
