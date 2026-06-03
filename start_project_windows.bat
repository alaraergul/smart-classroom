@echo off
echo Starting Smart Classroom Project...

echo.
echo Starting Backend...
cd backend

if not exist venv (
    echo Creating Python virtual environment...
    python -m venv venv
)

call venv\Scripts\activate

echo Installing backend requirements...
pip install fastapi uvicorn pandas scikit-learn joblib python-multipart

echo Starting FastAPI backend...
start cmd /k "python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

cd ..

echo.
echo Starting Frontend...
cd frontend

echo Installing frontend packages...
npm install

echo Starting React frontend...
start cmd /k "npm run dev"

cd ..

echo.
echo Project is starting...
echo Backend: http://localhost:8000
echo Frontend: http://localhost:5173
pause