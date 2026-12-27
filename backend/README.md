# Finance Tracker API

Backend pencatatan pemasukan dan pengeluaran pribadi, dilengkapi tanya jawab dokumen berbasis RAG (LightRAG). API ini disiapkan untuk dipakai oleh website, aplikasi mobile, dan bot Telegram.

## Fitur

- Register dan login dengan JWT, password di-hash dengan Argon2
- Kategori pemasukan dan pengeluaran
- Transaksi dengan filter tanggal, jenis, dan kategori (soft delete)
- Ringkasan pemasukan, pengeluaran, saldo, dan rincian per kategori
- Dokumen untuk RAG (teks, `.txt`, `.md`) dengan jawaban beserta sumbernya
- Data tiap pengguna terpisah

## Teknologi

| Bagian | Teknologi |
|---|---|
| API | Python 3.12, FastAPI, Pydantic |
| Database | Neon PostgreSQL, pgvector, SQLAlchemy (async), Alembic |
| RAG | LightRAG |
| LLM dan embedding | Gemini (endpoint kompatibel OpenAI) |
| Tooling | uv, pytest, Ruff, Podman |

## Arsitektur

```mermaid
flowchart LR
    C[Client] -->|JWT| A[FastAPI]
    A -->|akun dan transaksi| DB[(Neon PostgreSQL)]
    A -->|dokumen dan pertanyaan| R[LightRAG]
    R -->|vektor dan graf| DB
    R -->|LLM dan embedding| G[Gemini API]
```

## Struktur folder

```
.
├── app/
│   ├── main.py          # entry point
│   ├── config.py        # pengaturan dari .env
│   ├── db.py            # koneksi database
│   ├── models.py        # tabel
│   ├── schemas.py       # request dan response
│   ├── security.py      # password dan JWT
│   ├── rag.py           # integrasi LightRAG
│   └── routers/         # auth, categories, transactions, reports, rag
├── alembic/             # migrasi
├── tests/
├── Containerfile
└── pyproject.toml
```

## Persiapan

- Linux atau WSL2 (Ubuntu)
- [uv](https://docs.astral.sh/uv/) dan [Podman](https://podman.io/)
- Project [Neon](https://neon.com) dengan dua branch: `dev` dan `test`
- API key dari [Google AI Studio](https://aistudio.google.com/apikey)

## Konfigurasi

```bash
cp .env.example .env
cp .env.example .env.test
```

`.env` memakai branch `dev`, `.env.test` memakai branch `test`. Tulis nilai tanpa tanda kutip.

| Variabel | Wajib | Keterangan |
|---|---|---|
| `DATABASE_URL` | Ya | `postgresql+asyncpg://USER:PASSWORD@HOST/DB`, tanpa `?sslmode=...` |
| `DATABASE_URL_UNPOOLED` | Tidak | Koneksi direct, dipakai LightRAG jika diisi |
| `SECRET_KEY` | Ya | Buat dengan `openssl rand -hex 32` |
| `LLM_API_KEY` | Untuk RAG | API key Gemini |
| `LLM_MODEL` | Tidak | Default ada di `app/config.py` |
| `EMBEDDING_MODEL` | Tidak | Default ada di `app/config.py` |
| `EMBEDDING_DIM` | Tidak | Default `1536` |

Variabel `AWS_*` dan `S3_BUCKET` disiapkan untuk fitur unggah foto nota dan belum dipakai.

Mengganti model embedding setelah ada dokumen berarti dokumen harus diindeks ulang.

## Menjalankan secara lokal

```bash
uv sync
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

Dokumentasi interaktif tersedia di http://127.0.0.1:8000/docs.

## Menjalankan dengan Podman

```bash
podman build -t finance-api .
podman run --rm --env-file .env finance-api uv run --no-sync alembic upgrade head
podman run -d --replace --name finance-api \
  --env-file .env -p 8000:8000 \
  -v rag-data:/srv/rag_data \
  finance-api
curl http://127.0.0.1:8000/health
```

## Endpoint

Semua endpoint diawali `/api/v1`. Selain register dan login, semuanya butuh header `Authorization: Bearer <token>`.

| Method | Path | Keterangan |
|---|---|---|
| POST | `/auth/register` | Daftar akun |
| POST | `/auth/login` | Ambil access token (berlaku 15 menit) |
| GET, POST | `/categories` | Lihat dan tambah kategori |
| PATCH, DELETE | `/categories/{id}` | Ubah dan hapus kategori |
| GET, POST | `/transactions` | Lihat dan tambah transaksi |
| PATCH, DELETE | `/transactions/{id}` | Ubah dan hapus transaksi |
| GET | `/reports/summary?from=&to=` | Ringkasan per periode |
| GET, POST | `/rag/documents` | Lihat dan tambah dokumen |
| POST | `/rag/documents/file` | Unggah `.txt` atau `.md` (maks. 200 KB) |
| DELETE | `/rag/documents/{id}` | Hapus dokumen |
| POST | `/rag/query` | Tanya isi dokumen |

Dokumen diproses di latar belakang. Status berubah dari `processing` menjadi `ready` atau `failed`.

```json
POST /api/v1/rag/query
{ "question": "Apa yang harus dilakukan setelah toko tutup?" }
```

## Tes

```bash
(set -a; source .env.test; set +a; uv run alembic upgrade head)
uv run pytest -v
uv run ruff check .
```

Tes RAG memakai LLM dan embedding tiruan, sehingga tidak menghabiskan kuota.

## Keterbatasan

- Belum ada pembatasan percobaan login atau jumlah request
- Belum ada refresh token dan reset password
- Pemrosesan dokumen berjalan di satu proses server; jika server mati, status tertahan di `processing`
- Isi dokumen dikirim ke Gemini; jangan unggah data rahasia
- RAG menjawab dari dokumen, belum dari data transaksi

## Rencana

- [ ] Tanya data keuangan (tool calling)
- [ ] Input transaksi dari kalimat
- [ ] Endpoint chat dengan agent
- [ ] Bot Telegram
- [ ] Input dari foto nota
- [ ] Evaluasi akurasi, keamanan, CI, dan deployment