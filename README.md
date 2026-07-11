# 💼 JobStreet Scraper + AI Analyzer
![CI](https://github.com/bahrul-dev/jobstreet-scraper/actions/workflows/ci.yml/badge.svg)

A production-grade web scraping pipeline for **JobStreet Indonesia** — built with Python, Selenium, SQLite, and Groq LLM. Features a full Streamlit dashboard with AI-powered job matching, deduplication engine, and professional Excel export.

---

## 🚀 Key Features

| Feature | Detail |
|---|---|
| **Multi-page scraping** | Scrapes 1–999 pages per run, 3,000+ listings per session |
| **Anti-bot bypass** | CDP-injected navigator overrides, natural scroll, randomized delays |
| **Smart deduplication** | Fingerprint-based dedup (MD5 of title+company+location) across sessions |
| **Auto-stop** | Detects end-of-results automatically — no need to know total page count |
| **Detail extraction** | Opens each listing page to scrape full description + requirements |
| **AI scoring** | Groq/Llama 3.3-70b scores every listing 1–10 against your profile |
| **Rate limit handling** | Retry logic, exponential backoff, multi-API-key rotation |
| **Streamlit dashboard** | 6-tab GUI: Scraping · Raw Data · AI Results · Generate AI · History · Profile |
| **Excel export** | Professional styled `.xlsx` — raw data sheet + AI recommendations sheet |
| **CV parser** | Upload your CV (PDF/DOCX) to auto-fill your profile for AI matching |
| **Auto-cleanup** | Data older than 90 days is purged automatically on app launch |

---

## 🏗️ Architecture

```
main.py (Streamlit GUI)
├── scraper.py       — Selenium scraper: card data + detail page extraction
├── analyzer.py      — Groq LLM integration: AI scoring with rate limit handling
├── database.py      — SQLite persistence: schema, fingerprinting, dedup, filtering
├── exporter.py      — Excel export: styled raw + AI-enriched output
├── config.py        — Centralized configuration
├── cv_parser.py     — CV extraction (PDF/DOCX) for profile auto-fill
├── cek_duplikat_excel.py   — CLI utility: inspect + clean duplicates in Excel files
└── bersihkan_duplikat.py   — CLI utility: clean duplicates in SQLite DB with backup
```

### Data Flow

```
JobStreet → scraper.py → SQLite DB (raw) → analyzer.py (Groq AI) → SQLite DB (enriched)
                                                                           ↓
                                                                    exporter.py → .xlsx
```

---

## 📊 Sample Output

**Raw Data Sheet** — structured listing data:

| Judul | Perusahaan | Lokasi | Gaji | Tipe Kerja | Tanggal Post |
|---|---|---|---|---|---|
| Python Developer | PT Mitra Teknologi | Surabaya, Jawa Timur | Rp 8.000.000 – Rp 12.000.000/bulan | Full time | 2 hari yang lalu |
| Data Analyst | PT Inovasi Digital | Sidoarjo, Jawa Timur | Tidak dicantumkan | Full time | 5 hari yang lalu |

**AI Recommendations Sheet** — enriched with Groq scoring:

| Judul | Skor AI | Alasan AI | Rekomendasi |
|---|---|---|---|
| Python Developer | 9 | Skills Python dan web scraping sangat sesuai... | Apply segera — kualifikasi cocok 90% |
| Data Analyst | 7 | Background accounting relevan untuk data quality... | Pertimbangkan — ada gap di SQL requirement |

---

## ⚙️ Setup

### Prerequisites
- Python 3.10+
- Google Chrome
- Groq API key (free tier available at [console.groq.com](https://console.groq.com))

### Installation

```bash
git clone https://github.com/bahrul-dev/jobstreet-scraper
cd jobstreet-scraper
pip install -r requirements.txt
```

### Configuration

Create a `.env` file:
```env
# Single key
GROQ_API_KEY=gsk_your_key_here

# Multiple keys for rotation (comma-separated)
GROQ_API_KEY=gsk_key1,gsk_key2,gsk_key3
```

### Launch Chrome with Remote Debugging

**Windows:**
```cmd
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\chrome-debug"
```

**macOS:**
```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9222 --user-data-dir="/tmp/chrome-debug"
```

Then log in to [jobstreet.co.id](https://jobstreet.co.id) in that Chrome window.

### Run the App

```bash
streamlit run main.py
```

---

## 🖥️ Dashboard Tabs

| Tab | Description |
|---|---|
| 🚀 **Scraping** | Configure keyword, location, page count — start/stop scraping |
| 📄 **Data Mentah** | Browse & filter raw scraped data, export to Excel/CSV |
| ⭐ **Data Matang** | AI-scored listings with skor cards, score distribution chart |
| 🤖 **Generate AI** | Run Groq scoring on unanalyzed listings, queue management |
| 📅 **Riwayat & DB** | Session history, DB health, data age stats, manual cleanup |
| 👤 **Profil** | Edit your matching profile, upload CV for auto-fill |

---

## 🛠️ CLI Utilities

**Check duplicates in an Excel file:**
```bash
python cek_duplikat_excel.py results.xlsx
python cek_duplikat_excel.py results.xlsx --bersihkan   # also save clean version
```

**Clean duplicates in the SQLite database:**
```bash
python bersihkan_duplikat.py   # auto-backup before deleting
```

---

## 🧠 AI Scoring Logic

Each job listing is evaluated against your profile JSON by **Llama 3.3-70b** (via Groq API):

```json
{
  "skor": 8,
  "alasan": "Skill Python dan pengalaman data pipeline sangat relevan dengan deskripsi lowongan...",
  "rekomendasi": "Apply — kualifikasi teknis cocok, hanya perlu highlight pengalaman SQL"
}
```

- **Score ≥ 8** → Apply (green)
- **Score 6–7** → Consider (yellow)
- **Score < 6** → Skip (red)

Rate limits are handled automatically with retry + key rotation. Sessions can be paused and resumed at any time — unprocessed items remain in the queue.

---

## 📁 Output Files

All Excel files are saved to `outputs/` with timestamped filenames:
```
outputs/
├── jobstreet_sidoarjo_semua_hal30_mentah_20260706_2314.xlsx
└── jobstreet_sidoarjo_semua_hal30_matang_20260707_1530.xlsx
```

Each `.xlsx` (matang/enriched) contains 2 sheets:
- **Semua (Matang)** — all AI-scored listings
- **Rekomendasi (≥7)** — filtered top recommendations only

---

## 📦 Dependencies

```
selenium
streamlit
pandas
openpyxl
requests
python-dotenv
pypdf
python-docx
```

---

## 📌 Notes

- JobStreet blocks headless browsers — this tool uses an existing Chrome session via Remote Debugging Protocol (CDP), which behaves like a real user
- Data is stored in `jobstreet.db` (SQLite) — portable and zero-setup
- Listings older than 90 days are auto-purged on startup to keep the DB lean
- The fingerprint deduplication ensures the same job never appears twice, even if the URL tracking parameters change between scraping sessions

---

## 👤 Author

**Mukhamad Bahrul Ulum** — Python Automation & Data Specialist  
📧 ulumarbalas6@gmail.com | 🌐 [portfolio-ulum.vercel.app](https://portfolio-ulum.vercel.app) | 🐙 [github.com/bahrul-dev](https://github.com/bahrul-dev)
