"""Load test untuk RAG peraturan-rag (FastAPI /ask) — Locust.

Jalankan dari folder ini:
    pip install -r requirements.txt
    locust -f locustfile.py --host https://rag.marcondol.site
    # lalu buka http://localhost:8089 (UI), atau headless:
    ./run.sh

Setiap virtual user mengulang: tanya satu pertanyaan acak dari
questions.json ke POST /ask, lalu jeda 5-15 detik (meniru manusia
membaca jawaban). /health dicek sesekali sebagai kontrol.

Tujuan: menghasilkan traffic realistis supaya jejaknya kelihatan di
Langfuse (trace rag-ask) dan angka latensi/error rate-nya bisa dipakai
untuk SLO di Sprint 2. Mulai kecil (2-3 user, 5 menit), naik bertahap.
Setiap /ask memakai ~4.400 prompt token lewat 9router — perhitungkan
kuota/biaya provider sebelum menaikkan user/durasi.
"""

import json
import random
from pathlib import Path

from locust import HttpUser, between, task

QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text())


class RagUser(HttpUser):
    wait_time = between(5, 15)

    def on_start(self):
        # Locust mematikan trust_env (client mengabaikan proxy dari
        # environment). Di VM ini egress harus lewat proxy, jadi tanpa
        # ini semua request gagal. Di mini PC/laptop biasa tidak ada
        # proxy env, jadi baris ini tidak berpengaruh di sana.
        self.client.trust_env = True

    @task(10)
    def ask(self):
        q = random.choice(QUESTIONS)
        with self.client.post(
            "/ask",
            json={"question": q["question"]},
            name=f"/ask [{q['id']}]",
            catch_response=True,
            timeout=120,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"HTTP {resp.status_code}")
                return
            try:
                data = resp.json()
            except ValueError:
                resp.failure("bukan JSON")
                return
            if not data.get("answer") or not data.get("sources"):
                resp.failure("jawaban/sumber kosong")

    @task(1)
    def health(self):
        self.client.get("/health", name="/health")
