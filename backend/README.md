# Finance Tracker API

Backend pencatatan pemasukan dan pengeluaran pribadi.

## Fitur

- Register dan login (JWT, hash password Argon2)
- CRUD kategori dan transaksi (soft delete)
- Ringkasan pemasukan, pengeluaran, dan saldo

## Teknologi

Python 3.12, FastAPI, SQLAlchemy (async), Alembic, Neon PostgreSQL, uv, pytest, Podman

## Menjalankan secara lokal

1. Instal dependensi:

   ```bash
   uv sync
   ```

2. Salin file environment, lalu isi nilainya:

   ```bash
   cp .env.example .env
   cp .env.example .env.test
   ```

   Gunakan branch Neon yang berbeda untuk `.env` (dev) dan `.env.test` (test).

3. Jalankan migrasi di kedua database:

   ```bash
   uv run alembic upgrade head
   (set -a; source .env.test; set +a; uv run alembic upgrade head)
   ```

4. Jalankan server:

   ```bash
   uv run fastapi dev app/main.py
   ```

   Dokumentasi API: http://127.0.0.1:8000/docs

## Tes dan kualitas kode

```bash
uv run pytest -v
uv run ruff check .
uv run ruff format .
```

## Menjalankan dengan Podman

```bash
podman build -t api-keuangan .
podman run --rm --env-file .env -p 8000:8000 api-keuangan
```

## Endpoint

Semua endpoint diawali `/api/v1`.

| Method        | Path                         | Keterangan                  |
| ------------- | ---------------------------- | --------------------------- |
| POST          | `/auth/register`             | Daftar akun                 |
| POST          | `/auth/login`                | Ambil access token          |
| GET, POST     | `/categories`                | Daftar dan tambah kategori  |
| PATCH, DELETE | `/categories/{id}`           | Ubah dan hapus kategori     |
| GET, POST     | `/transactions`              | Daftar dan tambah transaksi |
| PATCH, DELETE | `/transactions/{id}`         | Ubah dan hapus transaksi    |
| GET           | `/reports/summary?from=&to=` | Ringkasan per periode       |
