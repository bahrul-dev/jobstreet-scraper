# ============================================================
# analyzer.py — AI scoring dengan retry + rate limit handler
# ============================================================

import json, requests, os, time
from dotenv import load_dotenv
from database import update_ai
from config import MODEL_AI

load_dotenv(override=True)

# ── Konfigurasi ───────────────────────────────────────────────
DELAY_ANTAR_REQUEST = 2.5   # detik — agar tidak langsung kena limit (Groq: 30 req/menit)
MAX_RETRY           = 3     # berapa kali retry saat kena 429
RETRY_WAIT_BASE     = 10    # detik tunggu pertama saat 429 (x2 tiap retry)

# Dukung multiple API key — pisah dengan koma di .env
# Contoh .env: GROQ_API_KEY=gsk_key1,gsk_key2,gsk_key3
def get_api_keys() -> list:
    load_dotenv(override=True)
    raw = os.environ.get("GROQ_API_KEY", "")
    return [k.strip() for k in raw.split(",") if k.strip()]

_key_index = 0

def get_key_aktif() -> str:
    keys = get_api_keys()
    if not keys: return ""
    return keys[_key_index % len(keys)]

def rotasi_key():
    global _key_index
    _key_index += 1
    keys = get_api_keys()
    return keys[_key_index % len(keys)] if keys else ""


def analisis_satu(item: dict, profil: dict) -> dict:
    """
    Return dict dengan key: skor, alasan, rekomendasi, status
    status: 'ok' | 'rate_limit' | 'error'
    """
    prompt = f"""
Kamu adalah career advisor Indonesia. Nilai kecocokan lowongan ini dengan profil kandidat.

PROFIL:
{json.dumps(profil, ensure_ascii=False, indent=2)}

LOWONGAN:
Judul      : {item.get('Judul')}
Perusahaan : {item.get('Perusahaan')}
Lokasi     : {item.get('Lokasi')}
Gaji       : {item.get('Gaji')}
Tipe       : {item.get('Tipe Kerja')}
Model      : {item.get('Model Kerja')}
Deskripsi  :
{str(item.get('Deskripsi',''))[:1500]}
Persyaratan:
{str(item.get('Persyaratan',''))[:800]}

Jawab HANYA JSON tanpa backtick:
{{"skor":<1-10>,"alasan":"<2-3 kalimat>","rekomendasi":"<apply/pertimbangkan/skip + alasan>"}}
"""
    for attempt in range(1, MAX_RETRY + 1):
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {get_key_aktif()}",
                    "Content-Type" : "application/json"
                },
                json={
                    "model"      : MODEL_AI,
                    "max_tokens" : 350,
                    "temperature": 0.3,
                    "messages"   : [
                        {"role":"system","content":"Kamu career advisor. Balas HANYA JSON valid."},
                        {"role":"user","content": prompt}
                    ]
                },
                timeout=30
            )

            # ── Rate limit (429) ──────────────────────────────
            if resp.status_code == 429:
                tunggu = RETRY_WAIT_BASE * attempt
                # Cek header Retry-After dari Groq kalau ada
                retry_after = resp.headers.get("retry-after") or \
                              resp.headers.get("x-ratelimit-reset-requests")
                if retry_after:
                    try: tunggu = int(float(retry_after)) + 2
                    except: pass

                # Coba rotasi key kalau ada key lain
                keys = get_api_keys()
                if len(keys) > 1:
                    kunci_baru = rotasi_key()
                    return {
                        "skor": "", "alasan": "", "rekomendasi": "",
                        "status": "rate_limit",
                        "pesan": f"Rate limit, rotasi ke key {_key_index % len(keys)+1}. Retry {attempt}/{MAX_RETRY}",
                        "tunggu": 2
                    }

                if attempt < MAX_RETRY:
                    return {
                        "skor": "", "alasan": "", "rekomendasi": "",
                        "status": "rate_limit",
                        "pesan": f"Rate limit! Tunggu {tunggu}s (retry {attempt}/{MAX_RETRY})",
                        "tunggu": tunggu
                    }
                else:
                    return {
                        "skor": "", "alasan": "", "rekomendasi": "",
                        "status": "rate_limit",
                        "pesan": f"Rate limit menetap setelah {MAX_RETRY}x retry. Skip sementara.",
                        "tunggu": 0
                    }

            # ── Auth error (401) ──────────────────────────────
            if resp.status_code == 401:
                return {
                    "skor": "", "alasan": "", "rekomendasi": "",
                    "status": "error",
                    "pesan": "API key tidak valid. Cek file .env"
                }

            if resp.status_code >= 400:
                # Tampilkan pesan error asli dari Groq (mis. model deprecated,
                # invalid_request_error, dll) supaya gampang didiagnosis —
                # bukan cuma "KeyError: choices" yang membingungkan.
                try:
                    pesan_err = resp.json().get("error", {}).get("message", resp.text[:200])
                except Exception:
                    pesan_err = resp.text[:200]
                return {
                    "skor":"","alasan":"","rekomendasi":"",
                    "status":"error",
                    "pesan": f"Groq API error {resp.status_code}: {pesan_err}"
                }

            # ── Parse response ────────────────────────────────
            raw  = resp.json()["choices"][0]["message"]["content"].strip()
            raw  = raw.replace("```json","").replace("```","").strip()
            data = json.loads(raw)
            return {
                "skor"       : data.get("skor",""),
                "alasan"     : data.get("alasan",""),
                "rekomendasi": data.get("rekomendasi",""),
                "status"     : "ok",
                "pesan"      : "Berhasil"
            }

        except json.JSONDecodeError:
            # Response bukan JSON valid
            return {
                "skor": "", "alasan": "", "rekomendasi": "",
                "status": "error",
                "pesan": "Response AI tidak valid (bukan JSON)"
            }
        except requests.Timeout:
            if attempt < MAX_RETRY:
                time.sleep(5)
                continue
            return {
                "skor":"","alasan":"","rekomendasi":"",
                "status":"error","pesan":"Timeout setelah 3x retry"
            }
        except Exception as e:
            return {
                "skor":"","alasan":"","rekomendasi":"",
                "status":"error","pesan":str(e)
            }

    return {"skor":"","alasan":"","rekomendasi":"","status":"error","pesan":"Gagal semua retry"}


def jalankan_analisis(data: list, profil: dict, callback=None, cek_stop=None) -> dict:
    """
    Return:
    {
      "berhasil" : [...],  # list item yang sukses dianalisis
      "gagal"    : [...],  # list item yang error (tidak ditandai analyzed)
      "skip"     : [...],  # list item yang kena rate limit permanen
      "berhenti" : bool,   # True kalau dihentikan oleh cek_stop()
    }

    cek_stop: fungsi opsional tanpa argumen yang return True kalau user
    menekan tombol Stop. Dicek sebelum tiap item — item yang belum
    diproses TIDAK ditandai analyzed, jadi otomatis masuk antrian lagi
    saat "Generate AI" ditekan lagi nanti (bisa lanjut kapan saja).
    """
    global _key_index
    _key_index = 0   # reset rotasi key tiap sesi

    total    = len(data)
    berhasil = []
    gagal    = []
    skip     = []
    berhenti = False

    for i, item in enumerate(data):
        if cek_stop and cek_stop():
            berhenti = True
            if callback:
                callback(int(i/total*100), f"⏹️ Dihentikan oleh user di item {i+1}/{total}.")
            break

        jid = item.get("_job_id") or item.get("job_id","")

        if callback:
            callback(
                int(i/total*100),
                f"[{i+1}/{total}] {item.get('Judul','')[:30]}... "
                f"(✅{len(berhasil)} ❌{len(gagal)} ⏭️{len(skip)})"
            )

        hasil = analisis_satu(item, profil)

        if hasil["status"] == "ok":
            # ── Sukses → update DB, tandai analyzed ──────────
            item["Skor AI"]     = hasil["skor"]
            item["Alasan AI"]   = hasil["alasan"]
            item["Rekomendasi"] = hasil["rekomendasi"]
            if jid:
                update_ai(jid, hasil["skor"], hasil["alasan"], hasil["rekomendasi"])
            berhasil.append(item)
            time.sleep(DELAY_ANTAR_REQUEST)  # jeda normal antar request

        elif hasil["status"] == "rate_limit":
            tunggu = hasil.get("tunggu", RETRY_WAIT_BASE)
            if callback:
                callback(int(i/total*100),
                         f"⏳ {hasil['pesan']} — tunggu {tunggu}s...")
            if tunggu > 0:
                time.sleep(tunggu)
                # Retry sekali lagi setelah tunggu
                hasil2 = analisis_satu(item, profil)
                if hasil2["status"] == "ok":
                    item["Skor AI"]     = hasil2["skor"]
                    item["Alasan AI"]   = hasil2["alasan"]
                    item["Rekomendasi"] = hasil2["rekomendasi"]
                    if jid:
                        update_ai(jid, hasil2["skor"], hasil2["alasan"], hasil2["rekomendasi"])
                    berhasil.append(item)
                    time.sleep(DELAY_ANTAR_REQUEST)
                else:
                    # Masih gagal → skip, JANGAN tandai analyzed
                    item["_error"] = hasil2["pesan"]
                    skip.append(item)
            else:
                item["_error"] = hasil["pesan"]
                skip.append(item)

        else:
            # ── Error lain → JANGAN tandai analyzed ──────────
            item["_error"] = hasil["pesan"]
            gagal.append(item)
            time.sleep(1)   # jeda kecil sebelum lanjut

    return {
        "berhasil": berhasil,
        "gagal"   : gagal,
        "skip"    : skip,
        "berhenti": berhenti,
    }