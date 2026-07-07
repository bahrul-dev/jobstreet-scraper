# ============================================================
# cv_parser.py — Parse CV (PDF/DOCX) → profil JSON via AI
# ============================================================

import json, requests, os, tempfile
from dotenv import load_dotenv
from config import MODEL_AI

load_dotenv(override=True)

def baca_pdf(file_bytes: bytes) -> str:
    try:
        import pypdf
        import io
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    except ImportError:
        try:
            import pdfplumber, io
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                return "\n".join(p.extract_text() or "" for p in pdf.pages)
        except:
            return ""

def baca_docx(file_bytes: bytes) -> str:
    try:
        import docx, io
        doc = docx.Document(io.BytesIO(file_bytes))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except ImportError:
        return ""

def ekstrak_teks_cv(file_bytes: bytes, nama_file: str) -> str:
    ext = nama_file.lower().split(".")[-1]
    if ext == "pdf":
        return baca_pdf(file_bytes)
    elif ext in ("docx","doc"):
        return baca_docx(file_bytes)
    return ""

def parse_cv_dengan_ai(teks_cv: str) -> tuple:
    """Kirim teks CV ke Groq → ekstrak profil terstruktur.
    Return: (profil_dict, pesan_error). profil_dict kosong {} kalau gagal,
    pesan_error berisi alasan asli (biar gampang didiagnosis)."""
    api_key = os.environ.get("GROQ_API_KEY","").split(",")[0].strip()
    if not api_key:
        return {}, "GROQ_API_KEY belum diisi di file .env"

    prompt = f"""
Ekstrak informasi dari CV berikut menjadi JSON profil kandidat.

CV:
\"\"\"
{teks_cv[:4000]}
\"\"\"

Kembalikan HANYA JSON ini (tanpa backtick, tanpa komentar):
{{
  "nama"          : "<nama lengkap>",
  "posisi_target" : ["<posisi1>","<posisi2>"],
  "pengalaman"    : "<ringkasan pengalaman kerja dalam 3-4 kalimat>",
  "skill"         : ["<skill1>","<skill2>","..."],
  "pendidikan"    : "<pendidikan terakhir + institusi>",
  "lokasi"        : "<kota domisili>",
  "preferensi"    : "<preferensi kerja jika ada, atau kosong>"
}}

Untuk posisi_target: inferensikan dari skill dan pengalaman (5-10 posisi relevan).
Untuk skill: ekstrak semua skill teknis dan non-teknis yang disebutkan.
"""
    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}",
                     "Content-Type": "application/json"},
            json={
                "model"      : MODEL_AI,
                "max_tokens" : 1000,
                "temperature": 0.1,
                "messages"   : [
                    {"role":"system","content":"Kamu ekstrak data CV. Balas HANYA JSON valid."},
                    {"role":"user","content": prompt}
                ]
            },
            timeout=45
        )
        if resp.status_code >= 400:
            try:
                pesan = resp.json().get("error", {}).get("message", resp.text[:200])
            except Exception:
                pesan = resp.text[:200]
            print(f"[CV Parser] Error {resp.status_code}: {pesan}")
            return {}, f"Groq API error {resp.status_code}: {pesan}"

        raw  = resp.json()["choices"][0]["message"]["content"].strip()
        raw  = raw.replace("```json","").replace("```","").strip()
        return json.loads(raw), ""
    except json.JSONDecodeError:
        return {}, "Response AI tidak valid (bukan JSON)"
    except Exception as e:
        print(f"[CV Parser] Error: {e}")
        return {}, str(e)

def proses_upload_cv(file_bytes: bytes, nama_file: str) -> tuple:
    """
    Return: (profil_dict, teks_cv, pesan_error)
    profil_dict kosong {} jika gagal, pesan_error berisi alasan asli.
    """
    teks = ekstrak_teks_cv(file_bytes, nama_file)
    if not teks.strip():
        return {}, "", "Tidak bisa mengekstrak teks dari file ini (cek format PDF/DOCX, atau file hasil scan tanpa teks)."
    profil, err = parse_cv_dengan_ai(teks)
    return profil, teks, err