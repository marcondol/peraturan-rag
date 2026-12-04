# Korpus RAG — siap dimasukkan ke pgvector

Disiapkan Jumat 27 Nov 2026 malam (18:54 WIB), supaya besok pagi tinggal load.
Semua file ada di folder ini (`hidden_files/rag-prepared/` di VM ini) — **bukan**
di repo git (total ~175 MB, terlalu besar untuk GitHub; jangan di-commit).

## Isi folder

| File | Isi |
|---|---|
| `<stem>.jsonl` (18 file) | Satu file per peraturan; tiap baris satu chunk: `{"id", "source", "text", "embedding"}` |
| `manifest.json` | Total chunk, jumlah per file, model, dimensi, parameter chunking, timestamp |
| `load_prepared.py` | Loader: baca semua `.jsonl`, buat skema, insert ke `rag_documents` |
| `prepare_embeddings.py` | Script yang dipakai untuk membuat file-file di atas (bisa di-run ulang; dia skip chunk yang sudah jadi, lihat `progress.json`) |
| `progress.json` | Checkpoint per file (dipakai resume) |
| `prepare.log` | Log lengkap run embedding |

## Yang sudah disiapkan

- **3.201 chunk dari 18 peraturan** (chunking pakai `app/ingest.py` `chunk_file()`
  persis: ~1.200 karakter, overlap 150; ID `{stem}#{i}-{j}`, prefix `[Pasal ...]`
  di depan chunk bila ketemu). Jumlahnya sama persis dengan hitungan 27 Nov pagi.
- **Embedding: model `nvidia/nvidia/nemotron-3.5-embed-8b` via 9router**
  (`https://9router.marcondol.site/v1/embeddings`, `input_type: "passage"`),
  **4.096 dimensi** per chunk. Router meng-echo model sebagai
  `nvidia/nemotron-3.5-embed-8b`. Tidak ada kegagalan selama run
  (107 batch × 32 chunk, ~8 menit, tanpa retry).
- **Verifikasi setelah selesai:** total 3.201 baris di 18 file; semua embedding
  tepat 4.096 float; tidak ada teks kosong; semua 3.201 ID unik; jumlah per file
  sama dengan `chunk_file()`; spot-check 3 chunk awal menunjukkan prefix
  `[Pasal ...]` dan `source` yang benar. `load_prepared.py` lolos `py_compile`.

Per-file (chunk): pp-71-2010-sap 983, pmk-62-2023 483, pmk-32-2025-sbm-2026 426,
pmk-107-2024 225, pmk-41-2026 177, perbpk-1-2017-spkn 162, perpres-16-2018 152,
pp-45-2013-apbn 126, pmk-113-2012-perjadin 93, perpres-12-2021 82, uu-1-2004 55,
uu-17-2003 55, pp-50-2018 47, pp-60-2008-spip 32, pmk-119-2023 29,
uu-15-2006-bpk 29, pp-8-2006-pelaporan 28, uu-15-2004 17.

## Besok pagi — langkah load (di mini PC)

Folder ini masih di VM ini, jadi **salin dulu ke mini PC** (mis. `scp`/`rsync`
lewat jalur yang biasa dipakai; ~175 MB), lalu di mini PC:

```bash
# 1. Di folder repo peraturan-rag, nyalakan Postgres pgvector:
docker compose up -d

# 2. Masuk ke folder hasil salinan:
cd <folder rag-prepared di mini PC>

# 3. Pakai RAG_DATABASE_URL yang sama seperti di .env repo
#    (nilai yang dipakai aplikasi; jangan ketik password di tempat lain):
export RAG_DATABASE_URL="$(grep '^RAG_DATABASE_URL=' /path/ke/repo/.env | cut -d= -f2-)"

# 4. Load (butuh psycopg; kalau belum ada: pip install "psycopg[binary]"
#    atau pip install -r <repo>/app/requirements.txt):
python3 load_prepared.py --app-dir <repo>/app
```

`--app-dir` wajib di mini PC (default-nya menunjuk path VM ini, dan script
akan protes jelas kalau salah). Loader memanggil `ensure_schema` dari
`app/rag.py` (buat extension `vector` + tabel `rag_documents` `vector(4096)`)
dan insert dengan statement yang sama seperti `ingest.py`
(`INSERT ... ON CONFLICT (id) DO UPDATE`), jadi **aman di-run ulang** —
chunk yang sama hanya ditimpa.

Hasil yang diharapkan:

```
18 file JSONL -> 3201 chunk dibaca
Skema siap: rag_documents (vector(4096))
  3201/3201 chunk tersimpan
Selesai: 3201 chunk dimuat; rag_documents sekarang berisi 3201 baris
```

Lalu tes retrieval: `curl` ke `/ask` — jawaban sekarang harus pakai sitasi
dari pgvector, bukan fallback keyword.

## Yang masih belum teruji (jujur)

- **Loader belum pernah diuji end-to-end di sini** — VM ini tidak punya
  Postgres (`psycopg` bahkan belum terinstal di sini). Insert sungguhan
  pertama adalah langkah besok pagi di atas. Kalau `load_prepared.py`
  gagal, pesannya akan menyebut penyebabnya (koneksi, skema, atau data);
  file `.jsonl`-nya sendiri sudah terverifikasi lengkap, jadi masalahnya
  hampir pasti di sisi DB/koneksi, bukan di data.
- Setelah load berhasil, yang masih belum teruji: `/ask` dengan retrieval
  pgvector, Langfuse, dan status run CI di main.
