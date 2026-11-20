# BookIt: run guide

## 1. Copy the files into your project
Copy everything in this folder over your existing `bookit/` project (replace when asked).
Keep your own `backend/.env` and `backend/alembic.ini`, and your existing `alembic/versions/` files.
New: `backend/alembic/env.py` (replaces yours), the `frontend/` folder, `.github/`, `backend/Dockerfile`.

## 2. Add these lines to `backend/.env`
```
REDIS_URL=redis://127.0.0.1:6380/0
SECRET_KEY=put-a-long-random-string-here
WEBHOOK_SECRET=put-another-random-string-here
ENV=dev
CORS_ORIGINS=http://localhost:5173
```

## 3. Backend (from `bookit\backend`, venv active)
```
pip install -r requirements.txt
cd ..
docker compose up -d
cd backend
alembic revision --autogenerate -m "bookings payments working hours"
alembic upgrade head
python -m scripts.seed_demo
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

## 4. Background jobs (two more terminals, venv active, in `backend`)
```
celery -A app.worker.celery_app worker --loglevel=info --pool=solo
celery -A app.worker.celery_app beat --loglevel=info
```

## 5. Frontend (from `bookit\frontend`)
```
copy .env.example .env
npm install
npm run dev
```
Open http://localhost:5173 . Demo business: http://localhost:5173/b/demo-salon
Owner login after seeding: owner@demo.io / password123

## 6. Tests (from `bookit\backend`)
```
pytest -q
```
Uses a separate database called `bookit_test`, created automatically.

## 7. Everything in containers
```
docker compose --profile app up --build
```
