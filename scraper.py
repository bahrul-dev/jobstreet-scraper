# ============================================================
# scraper.py — Scraping JobStreet (mentah, tanpa AI)
# ============================================================

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from datetime import datetime
from config import DEBUG_PORT, CARD_SEL, TIPE_VALID, BASE_URL
from database import init_db, filter_baru, simpan_batch, catat_sesi, reset_flag_baru
import time, random

DESKRIPSI_SEL = [
    "[data-automation='jobAdDetails']",
    "[data-automation='jobDescription']",
    "[data-testid='job-detail-section']",
    "div[class*='jobDescription']",
]
PERSYARATAN_SEL = [
    "[data-automation='jobRequirements']",
    "[data-automation='qualifications']",
    "[data-testid='job-requirements']",
]

def buat_driver(port=None):
    p = port or DEBUG_PORT
    options = Options()
    options.add_experimental_option("debuggerAddress", f"127.0.0.1:{p}")
    driver = webdriver.Chrome(options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": """
        Object.defineProperty(navigator,'webdriver',{get:()=>undefined});
        if(!window.chrome){window.chrome={runtime:{}};}
        Object.defineProperty(navigator,'languages',{get:()=>['id-ID','id','en-US','en']});
    """})
    return driver

def bangun_url(keyword="", lokasi="", halaman=1):
    base = f"{BASE_URL}/{keyword.lower().replace(' ','-')}-jobs" if keyword else f"{BASE_URL}/jobs"
    params = []
    if lokasi:   params.append(f"where={lokasi.replace(' ','+')}")
    if halaman>1: params.append(f"page={halaman}")
    return f"{base}?{'&'.join(params)}" if params else base

def scroll_natural(driver, total=900, steps=6):
    for _ in range(steps):
        driver.execute_script(f"window.scrollBy(0,{total//steps});")
        time.sleep(random.uniform(0.3, 0.7))

def scrape_halaman(driver, wait, keyword, lokasi):
    try:
        cards = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, CARD_SEL)))
    except TimeoutException:
        return []

    def teks(el, sel, fb="N/A"):
        try: return el.find_element(By.CSS_SELECTOR, sel).text.strip()
        except: return fb

    def attr(el, sel, at, fb="N/A"):
        try: return el.find_element(By.CSS_SELECTOR, sel).get_attribute(at)
        except: return fb

    hasil = []
    for idx, card in enumerate(cards):
        try:
            title   = teks(card, "[data-automation='jobTitle']")
            company = teks(card, "[data-automation='jobAdvertiser']")
            link    = attr(card, "a[data-automation^='recommendedJobLink']", "href")

            baris = [b.strip() for b in card.text.split("\n")
                     if b.strip() and b.strip() not in
                     ("Sembunyikan","Baru untuk kamu","Lamar","Apply",title,company)]

            tipe=lokasi_job=tanggal=model="N/A"
            gaji="Tidak dicantumkan"

            for b in baris:
                if b in TIPE_VALID:           tipe = b
                elif any(x in b for x in ["hari","minggu","bulan","jam","yang lalu","Baru"]): tanggal = b
                elif any(x in b for x in ["Rp","juta","ribu","/bulan","per bulan"]):          gaji = b
                elif any(x in b for x in ["WFH","Hybrid","Remote","Onsite","On-site"]):       model = b
                elif lokasi_job == "N/A":     lokasi_job = b

            hasil.append({
                "Judul"        : title,
                "Perusahaan"   : company,
                "Lokasi"       : lokasi_job,
                "Gaji"         : gaji,
                "Tipe Kerja"   : tipe,
                "Model Kerja"  : model,
                "Tanggal Post" : tanggal,
                "Deskripsi"    : "",
                "Persyaratan"  : "",
                "Link"         : link,
                "Keyword"      : keyword or "Semua",
                "Lokasi Filter": lokasi  or "Semua",
                "Scrape At"    : datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            if idx % 4 == 0:
                driver.execute_script("window.scrollBy(0,180);")
                time.sleep(random.uniform(0.3, 0.6))
        except:
            continue
    return hasil

def ambil_detail(driver, url, timeout=12):
    """Ambil deskripsi + persyaratan dari halaman detail lowongan."""
    if not url or url == "N/A":
        return "", ""
    try:
        driver.get(url)
        time.sleep(random.uniform(2, 3.5))

        # Scroll sedikit agar semua konten termuat
        driver.execute_script("window.scrollBy(0, 400);")
        time.sleep(0.5)

        deskripsi    = ""
        persyaratan  = ""

        # Coba ambil seluruh konten job ad sekaligus
        for sel in DESKRIPSI_SEL:
            try:
                el = WebDriverWait(driver, timeout).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, sel))
                )
                teks = el.text.strip()
                if teks:
                    deskripsi = teks
                    break
            except TimeoutException:
                continue

        # Coba ambil persyaratan terpisah (kalau ada selector khusus)
        for sel in PERSYARATAN_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = el.text.strip()
                if t and t != deskripsi:
                    persyaratan = t
                    break
            except:
                continue

        # Kalau persyaratan kosong, coba cari bagian "Syarat" / "Kualifikasi"
        # dari teks deskripsi yang sudah ada
        if not persyaratan and deskripsi:
            import re
            pola = r'(?i)(kualifikasi|persyaratan|requirement|syarat)[:\s]+(.*?)(?=\n\n|\Z)'
            m = re.search(pola, deskripsi, re.DOTALL)
            if m:
                persyaratan = m.group(0).strip()

        # Kalau semua selector gagal, tetap kosongkan — jangan simpan
        # string "Deskripsi tidak ditemukan" ke DB karena akan ikut ter-
        # kirim ke AI dan mengacaukan penilaian.
        return deskripsi, persyaratan

    except Exception as e:
        # BUG FIX: sebelumnya return f"Error: {e}" tersimpan ke kolom
        # deskripsi di DB sebagai teks valid → AI membaca "Error: ..."
        # sebagai isi lowongan. Return tuple kosong agar kolom DB tetap "".
        print(f"[Scraper] ambil_detail error: {e}")
        return "", ""

def jalankan_scraping(keyword, lokasi, max_pages, ambil_desk, debug_port, callback_progress=None):
    """
    Return: (list_baru, jumlah_skip)
    Hanya simpan data MENTAH (tanpa AI).
    """
    init_db()
    reset_flag_baru()
    driver    = buat_driver(debug_port)
    wait      = WebDriverWait(driver, 20)
    semua_raw = []

    try:
        # FASE 1 — Scrape semua kartu
        for hal in range(1, max_pages + 1):
            url = bangun_url(keyword, lokasi, hal)
            if callback_progress:
                callback_progress(int((hal-1)/max_pages*30), f"Scraping halaman {hal}/{max_pages}...")
            driver.get(url)
            time.sleep(random.uniform(3, 5))
            scroll_natural(driver)
            data = scrape_halaman(driver, wait, keyword, lokasi)
            semua_raw.extend(data)
            if not data: break
            if hal < max_pages: time.sleep(random.uniform(3, 6))

    except Exception as e:
        if callback_progress: callback_progress(30, f"Error scraping: {e}")

    # FASE 2 — Filter duplikat
    if callback_progress:
        callback_progress(32, f"Cek duplikat dari {len(semua_raw)} lowongan...")
    data_baru, jumlah_skip = filter_baru(semua_raw)

    if callback_progress:
        callback_progress(35, f"{len(data_baru)} baru · {jumlah_skip} duplikat dilewati")

    # FASE 3 — Ambil detail hanya untuk yang baru
    if ambil_desk and data_baru:
        total = len(data_baru)
        for i, item in enumerate(data_baru):
            if callback_progress:
                callback_progress(35 + int(i/total*55),
                    f"Detail [{i+1}/{total}] {item['Judul'][:30]}...")
            desk, pers = ambil_detail(driver, item["Link"])
            item["Deskripsi"]   = desk
            item["Persyaratan"] = pers
            time.sleep(random.uniform(1.5, 2.5))

    # FASE 4 — Simpan ke DB (mentah)
    simpan_batch(data_baru)
    catat_sesi(keyword, lokasi, len(data_baru), jumlah_skip)

    if callback_progress: callback_progress(98, "Selesai menyimpan...")
    return data_baru, jumlah_skip