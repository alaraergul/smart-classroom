@echo off
title Smart Classroom Launcher
echo Starting Smart Classroom Project...

cd /d C:\Users\Alara\Desktop\smart-classroom

echo.
echo Starting PostgreSQL Database with Docker...
docker compose up -d db

echo.
echo Starting Backend...
cd /d C:\Users\Alara\Desktop\smart-classroom\backend

if not exist venv (
    echo Creating Python virtual environment...
    python -m venv venv
)

call venv\Scripts\activate

echo Installing backend requirements...
python -m pip install fastapi "uvicorn[standard]" sqlalchemy psycopg2-binary "passlib[bcrypt]" bcrypt python-multipart pandas numpy scikit-learn joblib "pydantic[email]" email-validator python-dotenv

echo Opening backend in new window...
start "Smart Classroom Backend" cmd /k "cd /d C:\Users\Alara\Desktop\smart-classroom\backend && call venv\Scripts\activate && python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

echo.
echo Starting Frontend...
cd /d C:\Users\Alara\Desktop\smart-classroom\frontend

echo Installing frontend packages...
call npm install

echo Opening frontend in new window...
start "Smart Classroom Frontend" cmd /k "cd /d C:\Users\Alara\Desktop\smart-classroom\frontend && call npm run dev"

echo.
echo Waiting for frontend and backend to start...
timeout /t 10 /nobreak

echo Opening browser...
start http://localhost:5173
start http://localhost:8000/docs

echo.
echo Project is starting...
echo Backend: http://localhost:8000/docs
echo Frontend: http://localhost:5173
pause