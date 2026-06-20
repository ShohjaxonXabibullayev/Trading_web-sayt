# Trading Musobaqa Platformasi (Backend Setup)

Bu repository hozircha backend asosiy setup bosqichida.

## 1) Muhitni tayyorlash

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2) Environment sozlash

`.env.example` faylidan nusxa olib `.env` yarating:

```bash
cp .env.example .env  # Windows: copy .env.example .env
```

## 3) PostgreSQL ulash

PostgreSQLda bazani yarating:

- DB name: `trading_platform`
- User: `postgres` (yoki o'zingizniki)
- Password: `.env` ichidagi qiymatga mos bo'lsin

Keyin `.env` ichida `DATABASE_URL` ni yangilang:

`DATABASE_URL=postgres://USER:PASSWORD@HOST:PORT/DB_NAME`

## 4) Django run

```bash
python manage.py migrate
python manage.py runserver
```

## 5) Settings profillari

- Development: `Trading_web_sayt.settings.dev`
- Production: `Trading_web_sayt.settings.prod`

Productionda quyidagilarni albatta to'ldiring:

- `ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS`
- `DATABASE_URL`
- `SECRET_KEY`
