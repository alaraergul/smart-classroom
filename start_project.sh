#!/bin/bash

echo "Stopping old servers..."
pkill -f vite
pkill -f uvicorn
pkill -f ngrok

sleep 2

echo "Starting backend..."
cd backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000 &

cd ../frontend

echo "Starting frontend on port 5173..."
npm run dev -- --host 0.0.0.0 --port 5173 --strictPort &

sleep 5

echo "Starting ngrok for frontend..."
ngrok http 5173