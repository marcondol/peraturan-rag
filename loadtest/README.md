# Load Test — RAG peraturan-rag

Menghasilkan traffic realistis ke `POST /ask` supaya jejaknya kelihatan di
Langfuse (trace `rag-ask`) dan angka latensi/error rate-nya bisa dipakai
untuk SLO di Sprint 2 (Minggu 2).

## Isi

- `locustfile.py` — skenario Locust: tiap virtual user bertanya acak dari
  `questions.json`, jeda 5–15 detik (meniru manusia membaca jawaban),
  sesekali cek `/health`. Sukses = HTTP 200 + ada `answer` dan `sources`.
- `questions.json` — 8 pertanyaan dari korpus (7 terverifikasi/cek korpus,
  1 kontrol `uang-harian-sumbar` yang belum pernah dicek live — jangan
  jadikan bukti kebenaran sebelum dicek manual).
- `requirements.txt` — `locust>=2.0`.
- `run.sh` — jalan headless dengan default aman.

## Cara jalan (di mini PC atau laptop mana pun)

```bash
pip install -r requirements.txt

# Interaktif (UI di http://localhost:8089):
locust -f locustfile.py --host https://rag.marcondol.site

# Headless default: 3 user, ramp 1/detik, 5 menit:
bash run.sh

# Lebih besar, mis. 10 user 10 menit:
USERS=10 RUN_TIME=10m bash run.sh
```

## Yang perlu diperhatikan

- **Mini PC hidup 06:00–22:00, service tidak auto-start.** Sebelum load
  test, pastikan `docker compose up -d` sudah jalan di folder repo
  (`~/self_hosted/peraturan-rag`) dan `curl -s http://localhost:8000/health`
  menjawab ok.
- **Langfuse harus hidup kalau mau trace-nya tercatat.** Kalau Langfuse
  dimatikan, jawaban tetap keluar tapi tidak ada trace baru. Nyalakan dulu
  (`docker compose up -d` di `infra/langfuse`), jalankan load test,
  matikan lagi.
- **Biaya/token.** Setiap `/ask` memakai ~4.400 prompt token + ~150
  completion token lewat 9router. 3 user × 5 menit ≈ 30–60 request
  (≈ 150–250 ribu prompt token). Mulai kecil, naik bertahap, dan pantau
  `cost_usd` (saat ini 0.0 karena harga per token belum diisi di `.env`
  aplikasi — isi `LLM_PRICE_*_PER_1M` kalau mau angkanya nyata).
- **Target.** Default menembak URL publik `https://rag.marcondol.site`
  (jalur Cloudflare, sama seperti yang dipakai istri nanti). Untuk
  menguji tanpa Cloudflare, set `HOST=http://localhost:8000` saat jalan
  di mini PC.
- **Yang diukur Locust:** request/detik, latensi rata-rata/p50/p95/p99,
  dan failure rate — angka yang sama untuk dashboard SLO Sprint 2.

## Penempatan

Folder ini disiapkan di luar repo supaya gampang direview. Opsi penempatan
akhir (diputuskan bareng Minggu sore):
1. Masuk ke repo `peraturan-rag` sebagai folder `loadtest/` — satu repo,
   CI bisa menjalankan smoke test-nya.
2. Repo GitHub terpisah (mis. `peraturan-rag-loadtest`) — kalau mau
   benar-benar terpisah dari kode aplikasi.

## Verifikasi awal

Sudah dites dari VM Luna 4 Des 2026 (2 user, 60 detik, headless):
7 request, **0 gagal**, latensi median 4,3 detik, maks 20,9 detik
(pertanyaan `sap-7-komponen` — pantau ini untuk SLO).

**Jebakan yang sudah diperbaiki:** Locust mematikan `trust_env`, jadi
client-nya mengabaikan proxy dari environment. Di VM Luna egress harus
lewat proxy — tanpanya semua request gagal (`HTTP 0`, `SSLError:
WRONG_VERSION_NUMBER`). `on_start()` di `locustfile.py` menyalakan
kembali `trust_env`. Di mini PC/laptop biasa tidak ada proxy env, jadi
baris itu tidak berpengaruh di sana.
