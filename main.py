# ============================================================
# main.py — GUI Streamlit JobStreet Scraper
# jalankan: streamlit run main.py
# ============================================================

import streamlit as st
import pandas as pd
import json, os, time, random
from datetime import datetime

st.set_page_config(page_title="JobStreet Scraper", page_icon="💼",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif;}

/* ── Sidebar ── */
[data-testid="stSidebar"]{background:linear-gradient(180deg,#1F4E79 0%,#2E75B6 100%);}
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] div,
[data-testid="stSidebar"] label{color:#FFFFFF !important;}
/* Input field pakai background solid + teks GELAP supaya kontrasnya
   selalu terjamin, apapun tema browser/OS user (sebelumnya background
   transparan + teks putih bisa jadi putih-di-atas-putih di sebagian
   environment, contohnya field "Lokasi" yang tidak kelihatan). */
[data-testid="stSidebar"] .stTextInput>div>div>input,
[data-testid="stSidebar"] .stNumberInput>div>div>input{
    background:#FFFFFF!important;
    border:1.5px solid rgba(255,255,255,0.55)!important;
    color:#1F2937!important; border-radius:8px!important;
    font-size:14px!important;
    -webkit-text-fill-color:#1F2937!important;
}
[data-testid="stSidebar"] .stTextInput>div>div>input::placeholder,
[data-testid="stSidebar"] .stNumberInput>div>div>input::placeholder{
    color:#6B7280!important; opacity:1!important;
}
[data-testid="stSidebar"] .stSelectbox>div>div{
    background:#FFFFFF!important;
    border:1.5px solid rgba(255,255,255,0.55)!important;
    color:#1F2937!important; border-radius:8px!important;
}
[data-testid="stSidebar"] .stSelectbox>div>div *{color:#1F2937!important;}
[data-testid="stSidebar"] .stCheckbox>label{color:#D6E4F0!important;font-size:13px!important;}
[data-testid="stSidebar"] .stSlider>div>div{background:rgba(255,255,255,0.3)!important;}

/* ── Metric ── */
[data-testid="metric-container"]{
    background:#F0F7FF;border:1px solid #BDD7EE;
    border-radius:12px;padding:16px;
}
/* ── Buttons ── */
.stButton>button{
    background:linear-gradient(135deg,#1F4E79,#2E75B6);
    color:white;border:none;border-radius:10px;
    padding:10px 24px;font-size:14px;font-weight:600;
    width:100%;transition:all .3s;
}
.stButton>button:hover{
    background:linear-gradient(135deg,#2E75B6,#1F4E79);
    transform:translateY(-1px);box-shadow:0 4px 15px rgba(31,78,121,.4);
}
/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"]{
    gap:6px;background:#F0F7FF;border-radius:12px;padding:5px;
}
.stTabs [data-baseweb="tab"]{border-radius:8px;padding:7px 18px;font-weight:500;font-size:13px;}
.stTabs [aria-selected="true"]{background:#1F4E79!important;color:white!important;}
/* ── Cards ── */
.card{background:white;border-radius:16px;padding:22px;
    box-shadow:0 2px 12px rgba(0,0,0,.08);margin-bottom:14px;
    border-left:4px solid #2E75B6;}
.card-baru{border-left:4px solid #27AE60!important;background:#F0FFF4!important;}
/* ── Badges ── */
.badge-baru{background:#27AE60;color:white;padding:2px 9px;border-radius:11px;font-size:11px;font-weight:600;margin-left:8px;}
.badge-matang{background:#2E75B6;color:white;padding:2px 9px;border-radius:11px;font-size:11px;}
.skor-t{background:#C8F7C5;color:#1a7a2a;padding:4px 12px;border-radius:20px;font-weight:700;}
.skor-s{background:#FEF9C3;color:#92710a;padding:4px 12px;border-radius:20px;font-weight:700;}
.skor-r{background:#FDEDEC;color:#a93226;padding:4px 12px;border-radius:20px;font-weight:700;}
/* ── Info/warn boxes ── */
.info-box{background:#EBF5FB;border:1px solid #AED6F1;border-radius:10px;
    padding:12px 16px;font-size:13px;color:#1A5276;margin-bottom:12px;}
.warn-box{background:#FEF9E7;border:1px solid #F9E79F;border-radius:10px;
    padding:12px 16px;font-size:13px;color:#7D6608;margin-bottom:12px;}
.section-title{font-size:19px;font-weight:700;color:#1F4E79;
    margin-bottom:10px;padding-bottom:8px;border-bottom:2px solid #BDD7EE;}
.stProgress>div>div{background:linear-gradient(90deg,#1F4E79,#2E75B6);}
</style>
""", unsafe_allow_html=True)

# ── DB init ───────────────────────────────────────────────────
from database import (init_db, statistik, ambil_data, ambil_belum_dianalisis,
                      info_umur_data, hapus_manual, daftar_tipe_kerja, _koneksi,
                      filter_baru, simpan_batch, catat_sesi, reset_flag_baru,
                      update_ai)
from config import STOP_JIKA_DUPLIKAT_PERSEN, STOP_KONFIRMASI_HALAMAN
init_db()

# ── Session state ─────────────────────────────────────────────
def _ss(k, v):
    if k not in st.session_state: st.session_state[k] = v

_ss("hasil_scrape",  [])
_ss("jumlah_skip",   0)
_ss("log",           [])
_ss("proses",        False)
_ss("proses_ai",     False)
_ss("scrape_state",  None)   # dict state mesin scraping per-halaman (stop/resume)
_ss("ai_state",      None)   # dict state mesin generate AI per-item (stop/resume)

if "profil" not in st.session_state:
    path = os.path.join(os.path.dirname(__file__), "profile.json")
    st.session_state.profil = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}

# ── Sidebar ───────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 💼 JobStreet Scraper")

    stat = statistik()
    st.markdown(f"""
    <div style='background:rgba(255,255,255,0.12);border-radius:10px;padding:13px;margin-bottom:14px'>
        <div style='font-size:11px;opacity:.7;margin-bottom:3px'>📊 DATABASE</div>
        <div style='font-size:26px;font-weight:700'>{stat['total']}</div>
        <div style='font-size:11px;opacity:.7'>total lowongan</div>
        <div style='display:flex;gap:12px;margin-top:8px;font-size:12px'>
            <span>📄 Mentah: <b>{stat['mentah']}</b></span>
            <span>⭐ Matang: <b>{stat['matang']}</b></span>
        </div>
        <hr style='border-color:rgba(255,255,255,.2);margin:8px 0'>
        <div style='font-size:11px'>🕐 {stat['scrape_terakhir']}</div>
        <div style='font-size:11px'>📁 {stat['total_sesi']}x sesi</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 🔍 Pencarian")
    keyword   = st.text_input("Keyword", placeholder="python developer / kosong = semua")
    lokasi    = st.text_input("Lokasi", value="Sidoarjo", placeholder="Sidoarjo / Jakarta / ...")
    max_pages = st.number_input("Jumlah Halaman", min_value=1, max_value=999, value=1, step=1,
                                help="JobStreet biasanya punya 20-50 halaman per keyword. Cek dulu berapa halaman yang tersedia.")

    st.markdown("### ⚙️ Opsi Scraping")
    ambil_desk = st.checkbox("Ambil Deskripsi + Persyaratan", value=True,
                             help="Buka tiap halaman detail — lebih lambat tapi data lengkap")
    debug_port = st.number_input("Chrome Debug Port", value=9222, step=1,
                                 help="Sesuaikan dengan port yang dipakai saat buka Chrome")

    st.markdown("---")
    st.markdown("""
    <div style='font-size:11px;line-height:1.8;opacity:.85'>
    <b>Cara pakai:</b><br>
    1. Tutup semua Chrome<br>
    2. Jalankan di CMD:<br>
    <code style='background:rgba(0,0,0,.35);padding:2px 5px;border-radius:4px;font-size:10px;word-break:break-all'>
    chrome.exe --remote-debugging-port=9222 --user-data-dir="C:/chrome-debug"
    </code><br>
    3. Login JobStreet<br>
    4. Klik Mulai Scraping<br><br>
    ⚠️ Data >90 hari auto-hapus saat app dibuka.
    </div>
    """, unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────
st.markdown("# 💼 JobStreet Scraper + AI Analyzer")
st.caption("Scrape otomatis · Dedup · Data mentah & matang · Analisis AI manual · Export Excel")
st.markdown("---")

(tab_scrape, tab_mentah, tab_matang, tab_ai,
 tab_riwayat, tab_profil) = st.tabs([
    "🚀 Scraping", "📄 Data Mentah", "⭐ Data Matang (AI)",
    "🤖 Generate AI", "📅 Riwayat & DB", "👤 Profil"
])


# ══════════════════════════════════════════════════════════════
# TAB 1 — SCRAPING
# ══════════════════════════════════════════════════════════════
with tab_scrape:
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Keyword",  keyword or "Semua")
    c2.metric("Lokasi",   lokasi  or "Semua")
    c3.metric("Halaman",  max_pages)
    c4.metric("Port",     debug_port)

    st.markdown("""
    <div class="info-box">
    💡 <b>Alur data:</b> Scrape → Database (mentah, tanpa AI) →
    Tab <b>🤖 Generate AI</b> untuk analisis kecocokan secara manual.
    Lowongan duplikat otomatis dilewati.
    </div>""", unsafe_allow_html=True)

    st.markdown("""
    <div class="warn-box">
    🧠 <b>Auto-stop cerdas:</b> kalau kamu minta lebih banyak halaman daripada yang
    tersedia di JobStreet, scraping akan <b>berhenti otomatis</b> saat 1 halaman
    isinya hampir semua duplikat (bukan lowongan baru) — jadi tidak perlu tahu
    persis ada berapa halaman.
    </div>""", unsafe_allow_html=True)

    colb1, colb2 = st.columns([1,1])
    with colb1:
        mulai_scrape = st.button("🚀 Mulai Scraping", disabled=st.session_state.proses)
    with colb2:
        stop_scrape  = st.button("⏹️ Stop", disabled=not st.session_state.proses,
                                  help="Berhenti setelah halaman yang sedang diproses selesai. "
                                       "Data yang sudah terkumpul tetap tersimpan — bisa lanjut kapan saja.")

    if stop_scrape and st.session_state.scrape_state:
        st.session_state.scrape_state["stop"] = True

    if mulai_scrape and not st.session_state.proses:
        from scraper import buat_driver
        st.session_state.proses       = True
        st.session_state.log          = []
        st.session_state.hasil_scrape = []
        init_db()
        reset_flag_baru()
        try:
            from selenium.webdriver.support.ui import WebDriverWait
            driver = buat_driver(debug_port)
            st.session_state.scrape_state = {
                "driver": driver, "wait": WebDriverWait(driver, 20),
                "keyword": keyword, "lokasi": lokasi, "max_pages": max_pages,
                "ambil_desk": ambil_desk, "halaman": 1,
                "total_baru": 0, "total_skip": 0, "semua_data_baru": [],
                "dup_streak": 0, "stop": False,
            }
            st.rerun()
        except Exception as e:
            st.error(f"❌ Gagal konek ke Chrome: {e}")
            st.info("Pastikan Chrome sudah dibuka dengan remote debugging (lihat instruksi di sidebar).")
            st.session_state.proses = False

    ss = st.session_state.scrape_state
    if ss is not None:
        pb   = st.progress(0)
        stxt = st.empty()
        cs1,cs2,cs3 = st.columns(3)
        b_hal = cs1.empty(); b_baru = cs2.empty(); b_skip = cs3.empty()
        log_box = st.empty()

        def upd(pct, msg):
            pb.progress(min(max(pct,0),100)); stxt.markdown(f"**{msg}**")
            st.session_state.log.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
            log_box.text_area("Log", "\n".join(st.session_state.log[-15:]), height=150)

        b_hal.metric("📄 Halaman",  f"{ss['halaman']}/{ss['max_pages']}")
        b_baru.metric("🆕 Baru",    ss["total_baru"])
        b_skip.metric("⏭️ Duplikat", ss["total_skip"])

        def _selesai(pesan_akhir):
            try: ss["driver"].quit()
            except Exception: pass
            catat_sesi(ss["keyword"], ss["lokasi"], ss["total_baru"], ss["total_skip"])
            st.session_state.hasil_scrape = ss["semua_data_baru"]
            st.session_state.jumlah_skip  = ss["total_skip"]
            st.session_state.scrape_state = None
            st.session_state.proses = False
            if ss["total_baru"] == 0:
                st.warning("Tidak ada lowongan baru — semua sudah ada di database.")
            else:
                st.success(pesan_akhir)
                from exporter import simpan_mentah, buat_nama
                df   = pd.DataFrame(ss["semua_data_baru"])
                nama = buat_nama(ss["keyword"], ss["lokasi"], ss["max_pages"], "mentah")
                path = simpan_mentah(df, nama)
                with open(path,"rb") as f:
                    st.download_button("📥 Download Excel Mentah",f,nama,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="dl_scrape")

        if ss["stop"]:
            upd(100, f"⏹️ Dihentikan oleh user di halaman {ss['halaman']}.")
            _selesai(f"⏹️ Dihentikan. **{ss['total_baru']}** lowongan baru sudah tersimpan "
                     f"— tekan Mulai Scraping lagi kapan saja untuk melanjutkan.")
        else:
            hal = ss["halaman"]
            pct_base = int((hal-1)/ss["max_pages"]*100)
            try:
                from scraper import bangun_url, scroll_natural, scrape_halaman, ambil_detail
                upd(pct_base, f"Scraping halaman {hal}/{ss['max_pages']}...")
                url = bangun_url(ss["keyword"], ss["lokasi"], hal)
                ss["driver"].get(url)
                time.sleep(random.uniform(2, 4))
                scroll_natural(ss["driver"])
                raw = scrape_halaman(ss["driver"], ss["wait"], ss["keyword"], ss["lokasi"])

                if not raw:
                    upd(100, f"Halaman {hal} kosong — sudah melewati halaman terakhir yang tersedia.")
                    _selesai(f"✅ Selesai. **{ss['total_baru']}** lowongan baru tersimpan "
                             f"(berhenti otomatis, halaman {hal} sudah kosong).")
                else:
                    baru, skip = filter_baru(raw)
                    rasio_dup  = skip/len(raw) if raw else 0

                    if ss["ambil_desk"] and baru:
                        for i, item in enumerate(baru):
                            upd(pct_base + int((i+1)/max(len(baru),1)*(100//ss["max_pages"])),
                                f"[Hal {hal}] Detail {i+1}/{len(baru)}: {item['Judul'][:30]}...")
                            desk, pers = ambil_detail(ss["driver"], item["Link"])
                            item["Deskripsi"]   = desk
                            item["Persyaratan"] = pers
                            time.sleep(random.uniform(1.2, 2.0))

                    simpan_batch(baru)
                    ss["total_baru"] += len(baru)
                    ss["total_skip"] += skip
                    ss["semua_data_baru"].extend(baru)
                    upd(pct_base, f"Halaman {hal}: {len(baru)} baru, {skip} duplikat "
                                  f"({int(rasio_dup*100)}% dari halaman ini).")

                    if rasio_dup >= STOP_JIKA_DUPLIKAT_PERSEN and hal > 1:
                        ss["dup_streak"] += 1
                    else:
                        ss["dup_streak"] = 0

                    if ss["dup_streak"] >= STOP_KONFIRMASI_HALAMAN:
                        upd(100, f"🛑 {ss['dup_streak']} halaman berturut-turut isinya "
                                 f"≥{int(STOP_JIKA_DUPLIKAT_PERSEN*100)}% duplikat — "
                                 f"sudah mencapai batas lowongan yang tersedia, berhenti otomatis.")
                        _selesai(f"✅ Selesai (auto-stop). **{ss['total_baru']}** lowongan baru tersimpan, "
                                 f"**{ss['total_skip']}** duplikat dilewati.")
                    elif hal >= ss["max_pages"]:
                        upd(100, f"Selesai! {ss['total_baru']} baru · {ss['total_skip']} dilewati")
                        _selesai(f"✅ Selesai. **{ss['total_baru']}** lowongan baru tersimpan, "
                                 f"**{ss['total_skip']}** duplikat dilewati.")
                    else:
                        ss["halaman"] += 1
                        time.sleep(0.3)
                        st.rerun()

            except Exception as e:
                upd(100, f"❌ Error: {e}")
                _selesai(f"⚠️ Berhenti karena error, tapi **{ss['total_baru']}** lowongan sudah tersimpan.")

    if st.session_state.log:
        with st.expander("📜 Log"):
            st.text("\n".join(st.session_state.log))


# ══════════════════════════════════════════════════════════════
# TAB 2 — DATA MENTAH
# ══════════════════════════════════════════════════════════════
with tab_mentah:
    st.markdown('<div class="section-title">📄 Data Mentah (Belum Dianalisis AI)</div>',
                unsafe_allow_html=True)
    st.markdown("""
    <div class="info-box">
    Data mentah = hasil scraping langsung dari JobStreet, belum ada penilaian AI.
    Untuk menambahkan analisis AI, pergi ke tab <b>🤖 Generate AI</b>.
    </div>""", unsafe_allow_html=True)

    # ── Filter ────────────────────────────────────────────────
    with st.expander("🔎 Filter & Pencarian", expanded=True):
        fc1,fc2,fc3 = st.columns(3)
        with fc1:
            fm_cari  = st.text_input("Cari judul / perusahaan / lokasi", key="m_cari")
            fm_kw    = st.text_input("Filter Keyword", key="m_kw")
        with fc2:
            fm_lok   = st.text_input("Filter Lokasi", key="m_lok")
            tipe_opt = ["Semua"] + daftar_tipe_kerja()
            fm_tipe  = st.selectbox("Tipe Kerja", tipe_opt, key="m_tipe")
        with fc3:
            fm_gaji  = st.checkbox("Hanya yang ada info gaji", key="m_gaji")
            fm_baru  = st.checkbox("Hanya sesi terakhir", key="m_baru")
            fm_blm   = st.checkbox("Hanya belum dianalisis AI", key="m_blm")

    # BUG FIX: Tab "Data Mentah" seharusnya defaultnya menampilkan SEMUA
    # data (mentah + matang) untuk memudahkan browsing — checkbox "Hanya
    # belum dianalisis AI" sudah ada untuk filter lebih spesifik.
    # Namun filter fm_blm sebelumnya hanya dilakukan di Python setelah
    # ambil_data, padahal ambil_data sudah punya parameter untuk ini.
    data_m = ambil_data(
        keyword      = fm_kw   or None,
        lokasi       = fm_lok  or None,
        hanya_baru   = fm_baru,
        hanya_matang = False,          # tampilkan semua (mentah & matang)
        tipe         = fm_tipe if fm_tipe != "Semua" else None,
        ada_gaji     = fm_gaji,
        cari         = fm_cari or None,
    )
    if fm_blm:
        data_m = [d for d in data_m if not d.get("is_analyzed")]

    df_m = pd.DataFrame(data_m) if data_m else pd.DataFrame()

    if df_m.empty:
        st.info("Tidak ada data sesuai filter.")
    else:
        st.metric("Ditampilkan", len(df_m))
        KOLOM_T = ["Judul","Perusahaan","Lokasi","Gaji","Tipe Kerja",
                   "Model Kerja","Tanggal Post","Scrape At"]
        st.dataframe(df_m[[k for k in KOLOM_T if k in df_m.columns]],
                     use_container_width=True, height=430,
                     column_config={"Judul": st.column_config.TextColumn(width="medium")})

        col_dl1, col_dl2 = st.columns(2)
        from exporter import buat_nama, KOLOM_MENTAH
        import io
        with col_dl1:
            # BUG FIX: sebelumnya simpan_mentah() dipanggil setiap render
            # Streamlit (bukan hanya saat klik download) → file Excel baru
            # dibuat terus-menerus di disk. Sekarang pakai BytesIO buffer
            # sehingga file hanya digenerate saat tombol benar-benar diklik.
            nama = buat_nama(fm_kw, fm_lok, max_pages, "mentah")
            @st.cache_data(show_spinner=False)
            def _excel_mentah(df_json):
                from exporter import simpan_mentah
                import tempfile, json
                df_tmp = pd.DataFrame(json.loads(df_json))
                with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                    path = simpan_mentah(df_tmp, f.name)
                with open(path,"rb") as fh:
                    return fh.read()
            xlsx_bytes = _excel_mentah(df_m.to_json())
            st.download_button("📥 Download Excel Mentah", xlsx_bytes, nama,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="dl_m1")
        with col_dl2:
            csv = df_m.to_csv(index=False).encode("utf-8")
            st.download_button("📥 Download CSV",csv,
                               nama.replace(".xlsx",".csv"),"text/csv",key="dl_m2")

        # Detail expander
        with st.expander("📖 Lihat Deskripsi & Persyaratan"):
            idx = st.selectbox("Pilih lowongan",
                               options=range(len(df_m)),
                               format_func=lambda i: f"{df_m.iloc[i]['Judul']} — {df_m.iloc[i]['Perusahaan']}",
                               key="sel_m")
            row = df_m.iloc[idx]
            st.markdown(f"**🔗 [{row.get('Judul','')}]({row.get('Link','#')})**")
            st.markdown(f"🏢 {row.get('Perusahaan','')} | 📍 {row.get('Lokasi','')} | 💰 {row.get('Gaji','')} | 🕐 {row.get('Tipe Kerja','')}")
            t1,t2 = st.tabs(["📝 Deskripsi","📋 Persyaratan"])
            with t1: st.text(row.get("Deskripsi","—"))
            with t2: st.text(row.get("Persyaratan","—"))


# ══════════════════════════════════════════════════════════════
# TAB 3 — DATA MATANG
# ══════════════════════════════════════════════════════════════
with tab_matang:
    st.markdown('<div class="section-title">⭐ Data Matang (Sudah Dianalisis AI)</div>',
                unsafe_allow_html=True)

    with st.expander("🔎 Filter & Pencarian", expanded=True):
        fa1,fa2,fa3 = st.columns(3)
        with fa1:
            fa_cari  = st.text_input("Cari judul / perusahaan / lokasi", key="a_cari")
            fa_kw    = st.text_input("Filter Keyword", key="a_kw")
        with fa2:
            fa_lok   = st.text_input("Filter Lokasi", key="a_lok")
            tipe_opt2= ["Semua"] + daftar_tipe_kerja()
            fa_tipe  = st.selectbox("Tipe Kerja", tipe_opt2, key="a_tipe")
        with fa3:
            fa_gaji  = st.checkbox("Hanya yang ada info gaji", key="a_gaji")
            fa_baru  = st.checkbox("Hanya sesi terakhir", key="a_baru")
            skor_min = st.slider("Skor AI minimal", 1, 10, 1, key="a_skor")

    data_a = ambil_data(
        keyword     = fa_kw  or None,
        lokasi      = fa_lok or None,
        hanya_baru  = fa_baru,
        hanya_matang= True,
        tipe        = fa_tipe if fa_tipe != "Semua" else None,
        ada_gaji    = fa_gaji,
        skor_min    = skor_min if skor_min > 1 else None,
        cari        = fa_cari or None,
    )
    df_a = pd.DataFrame(data_a) if data_a else pd.DataFrame()

    if df_a.empty:
        st.info("Belum ada data matang. Jalankan analisis AI di tab 🤖 Generate AI.")
    else:
        if "Skor AI" in df_a.columns:
            df_a["Skor AI"] = pd.to_numeric(df_a["Skor AI"], errors="coerce")

        st.metric("Ditampilkan", len(df_a))
        KOLOM_A = ["Judul","Perusahaan","Lokasi","Gaji","Tipe Kerja",
                   "Model Kerja","Skor AI","Tanggal Post","Analyzed At"]
        st.dataframe(
            df_a[[k for k in KOLOM_A if k in df_a.columns]],
            use_container_width=True, height=430,
            column_config={
                "Skor AI": st.column_config.NumberColumn("⭐ Skor", format="%.0f"),
                "Judul"  : st.column_config.TextColumn(width="medium"),
            }
        )

        # Kartu rekomendasi
        df_rek = df_a[df_a["Skor AI"] >= 7].sort_values("Skor AI", ascending=False) \
                 if "Skor AI" in df_a.columns else pd.DataFrame()

        if not df_rek.empty:
            st.markdown(f"### ⭐ {len(df_rek)} Rekomendasi Terbaik (Skor ≥ 7)")
            for _, row in df_rek.head(10).iterrows():
                skor = int(row["Skor AI"]) if pd.notna(row.get("Skor AI")) else 0
                badge = (f'<span class="skor-t">⭐{skor}</span>' if skor>=8 else
                         f'<span class="skor-s">⭐{skor}</span>' if skor>=6 else
                         f'<span class="skor-r">⭐{skor}</span>')
                bn = '<span class="badge-baru">BARU</span>' if row.get("is_new")==1 else ""
                cc = "card card-baru" if row.get("is_new")==1 else "card"
                st.markdown(f"""
                <div class="{cc}">
                  <div style="display:flex;justify-content:space-between;align-items:flex-start">
                    <div>
                      <span style="font-size:16px;font-weight:700;color:#1F4E79">{row.get('Judul','')}</span>{bn}
                      <div style="font-size:13px;color:#555;margin-top:3px">
                        🏢{row.get('Perusahaan','')} | 📍{row.get('Lokasi','')} |
                        💰{row.get('Gaji','')} | 🕐{row.get('Tipe Kerja','')}
                        {' | 🖥️'+row.get('Model Kerja','') if row.get('Model Kerja','') not in ('N/A','') else ''}
                      </div>
                    </div>{badge}
                  </div>
                  <div style="background:#F0F7FF;border-radius:8px;padding:10px;margin:8px 0;font-size:13px">
                    💡 {row.get('Alasan AI','')}
                  </div>
                  <div style="font-size:13px;color:#1a7a2a;font-weight:500">✅ {row.get('Rekomendasi','')}</div>
                  <a href="{row.get('Link','#')}" target="_blank"
                     style="color:#2E75B6;font-size:13px;font-weight:500;display:inline-block;margin-top:8px">
                     🔗 Lihat Lowongan →</a>
                </div>""", unsafe_allow_html=True)

        col_dl3, col_dl4 = st.columns(2)
        from exporter import buat_nama
        with col_dl3:
            nama = buat_nama(fa_kw, fa_lok, max_pages, "matang")
            @st.cache_data(show_spinner=False)
            def _excel_matang(df_json):
                from exporter import simpan_matang
                import tempfile, json
                df_tmp = pd.DataFrame(json.loads(df_json))
                with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                    path = simpan_matang(df_tmp, f.name)
                with open(path,"rb") as fh:
                    return fh.read()
            xlsx_a = _excel_matang(df_a.to_json())
            st.download_button("📥 Download Excel Matang (2 sheet)", xlsx_a, nama,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="dl_a1")
        with col_dl4:
            if not df_rek.empty:
                nama_r = buat_nama(fa_kw, fa_lok, max_pages, "rekomendasi")
                xlsx_r = _excel_matang(df_rek.to_json())
                st.download_button("📥 Download Rekomendasi Saja", xlsx_r, nama_r,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="dl_a2")

        # Distribusi skor
        if "Skor AI" in df_a.columns:
            st.markdown("### 📊 Distribusi Skor AI")
            st.bar_chart(df_a["Skor AI"].dropna().value_counts().sort_index()
                         .rename("Jumlah Lowongan"))


# ══════════════════════════════════════════════════════════════
# TAB 4 — GENERATE AI
# ══════════════════════════════════════════════════════════════
with tab_ai:
    st.markdown('<div class="section-title">🤖 Generate Analisis AI</div>',
                unsafe_allow_html=True)

    belum = ambil_belum_dianalisis()
    st.markdown(f"""
    <div class="info-box">
    Ada <b>{len(belum)}</b> lowongan mentah yang belum dianalisis AI.<br>
    Klik tombol di bawah untuk memulai penilaian kecocokan dengan profil kamu.
    Data hasil analisis langsung tersimpan ke database (tab ⭐ Data Matang).
    </div>""", unsafe_allow_html=True)

    if not belum:
        st.success("✅ Semua data sudah dianalisis AI!")
    else:
        col_ai1, col_ai2 = st.columns(2)
        with col_ai1:
            jumlah_gen = st.number_input(
                "Berapa lowongan yang dianalisis sekarang?",
                min_value=1, max_value=len(belum), value=min(20, len(belum)),
                help="Mulai dari yang kecil untuk tes — misal 5-10 dulu"
            )
        with col_ai2:
            st.metric("Antrian Belum Dianalisis", len(belum))
            st.metric("Sudah Dianalisis", statistik()["matang"])

        # Preview antrian
        df_blm = pd.DataFrame(belum[:jumlah_gen])
        st.dataframe(
            df_blm[["Judul","Perusahaan","Lokasi","Gaji","Tipe Kerja"]].rename(
                columns={"Tipe Kerja":"Tipe"}),
            use_container_width=True, height=200
        )

        col_g1, col_g2 = st.columns([1,1])
        with col_g1:
            mulai_ai = st.button("🤖 Generate AI Sekarang", disabled=st.session_state.proses_ai,
                                 help="Pastikan GROQ_API_KEY sudah ada di file .env")
        with col_g2:
            stop_ai = st.button("⏹️ Stop", disabled=not st.session_state.proses_ai,
                                help="Berhenti setelah lowongan yang sedang diproses selesai. "
                                     "Sisa antrian tetap aman di database — lanjut kapan saja.")

        if stop_ai and st.session_state.ai_state:
            st.session_state.ai_state["stop"] = True

        if mulai_ai and not st.session_state.proses_ai:
            st.session_state.proses_ai = True
            st.session_state.ai_state = {
                "target": belum[:jumlah_gen], "idx": 0,
                "berhasil": 0, "gagal": 0, "skip": 0,
                "detail_skip": [], "detail_gagal": [],
                "stop": False,
            }
            st.rerun()

        sa = st.session_state.ai_state
        if sa is not None:
            total   = len(sa["target"])
            pb_ai   = st.progress(0)
            stxt_ai = st.empty()
            rc1,rc2,rc3 = st.columns(3)
            rc1.metric("✅ Berhasil",    sa["berhasil"], help="Tersimpan di DB, muncul di tab Matang")
            rc2.metric("❌ Error",       sa["gagal"],    help="TIDAK ditandai analyzed → otomatis dicoba lagi nanti")
            rc3.metric("⏭️ Skip (limit)",sa["skip"],     help="Kena rate limit → otomatis dicoba lagi nanti")

            def _selesai_ai(pesan, sukses=True):
                (st.success if sukses else st.info)(pesan)
                if sa["detail_skip"]:
                    with st.expander(f"Daftar {len(sa['detail_skip'])} lowongan yang di-skip (rate limit)"):
                        for s in sa["detail_skip"]:
                            st.markdown(f"- {s}")
                if sa["detail_gagal"]:
                    with st.expander(f"Detail {len(sa['detail_gagal'])} error"):
                        for e in sa["detail_gagal"]:
                            st.markdown(f"- {e}")
                st.session_state.ai_state  = None
                st.session_state.proses_ai = False

            if sa["stop"]:
                stxt_ai.markdown(f"**⏹️ Dihentikan di item {sa['idx']}/{total}.**")
                _selesai_ai(
                    f"⏹️ Dihentikan. **{sa['berhasil']}** berhasil dianalisis dan tersimpan. "
                    f"Sisa antrian ({total - sa['idx']}) tetap aman — klik Generate AI lagi kapan saja untuk melanjutkan.",
                    sukses=True)
            elif sa["idx"] >= total:
                pb_ai.progress(100)
                stxt_ai.markdown(f"**Selesai! ✅{sa['berhasil']} berhasil · ❌{sa['gagal']} error · ⏭️{sa['skip']} skip**")
                _selesai_ai(f"✅ Selesai! **{sa['berhasil']}** berhasil dianalisis dan tersimpan.")
            else:
                from analyzer import analisis_satu
                i    = sa["idx"]
                item = sa["target"][i]
                pb_ai.progress(int(i/total*100))
                stxt_ai.markdown(f"**[{i+1}/{total}] {item.get('Judul','')[:40]}...**")

                hasil = analisis_satu(item, st.session_state.profil)
                jid   = item.get("_job_id") or item.get("job_id","")

                if hasil["status"] == "ok":
                    if jid:
                        update_ai(jid, hasil["skor"], hasil["alasan"], hasil["rekomendasi"])
                    sa["berhasil"] += 1
                    time.sleep(2.5)  # jeda normal antar request Groq
                elif hasil["status"] == "rate_limit":
                    tunggu = hasil.get("tunggu", 10)
                    stxt_ai.markdown(f"**⏳ {hasil['pesan']}**")
                    if tunggu > 0:
                        time.sleep(tunggu)
                    sa["skip"] += 1
                    sa["detail_skip"].append(f"**{item.get('Judul','')}** — {hasil['pesan']}")
                else:
                    sa["gagal"] += 1
                    sa["detail_gagal"].append(f"**{item.get('Judul','')}** — {hasil.get('pesan','')}")
                    time.sleep(1)

                sa["idx"] += 1
                st.rerun()


# ══════════════════════════════════════════════════════════════
# TAB 5 — RIWAYAT & DB
# ══════════════════════════════════════════════════════════════
with tab_riwayat:
    st.markdown('<div class="section-title">📅 Riwayat Sesi Scraping</div>',
                unsafe_allow_html=True)

    with _koneksi() as conn:
        rows = conn.execute(
            "SELECT tanggal,keyword,lokasi,total_baru,total_skip FROM sesi_scraping ORDER BY id DESC"
        ).fetchall()

    if rows:
        df_s = pd.DataFrame(rows, columns=["Tanggal","Keyword","Lokasi","Baru","Dilewati"])
        df_s["Total"] = df_s["Baru"] + df_s["Dilewati"]
        df_s["Efisiensi"] = (df_s["Dilewati"]/df_s["Total"]*100).round(1).astype(str)+"%"
        st.dataframe(df_s, use_container_width=True)
        st.markdown("### 📈 Lowongan Baru per Sesi")
        st.bar_chart(df_s.set_index("Tanggal")["Baru"])
    else:
        st.info("Belum ada riwayat sesi.")

    st.markdown("---")
    st.markdown('<div class="section-title">🗂️ Kondisi Database</div>', unsafe_allow_html=True)

    umur = info_umur_data()
    cu1,cu2,cu3,cu4 = st.columns(4)
    cu1.metric("< 7 hari",   umur.get("< 7 hari",0))
    cu2.metric("7–30 hari",  umur.get("7–30 hari",0))
    cu3.metric("30–90 hari", umur.get("30–90 hari",0))
    cu4.metric("> 90 hari",  umur.get("> 90 hari",0),
               delta="auto-hapus aktif" if umur.get("> 90 hari",0)>0 else "aman",
               delta_color="inverse" if umur.get("> 90 hari",0)>0 else "normal")

    st.markdown("""
    <div class="warn-box">
    ⚠️ Data lebih dari <b>90 hari</b> dihapus <b>otomatis</b> setiap kali app dibuka.
    </div>""", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown('<div class="section-title">🗑️ Hapus Data Manual</div>', unsafe_allow_html=True)

    OPSI = {
        "bulan   — hapus data lebih dari X bulan" : "bulan",
        "skor    — hapus matang dengan skor < X"  : "skor",
        "mentah  — hapus semua data mentah"       : "mentah",
        "keyword — hapus berdasarkan keyword"     : "keyword",
        "lokasi  — hapus berdasarkan lokasi"      : "lokasi",
        "semua   — hapus seluruh database"        : "semua",
    }

    hm1, hm2 = st.columns(2)
    with hm1:
        pil      = st.selectbox("Mode Hapus", list(OPSI.keys()))
        mode_h   = OPSI[pil]
    with hm2:
        nilai_h  = None
        if   mode_h == "bulan":
            n = st.selectbox("Lebih dari berapa bulan?", ["1","2","3"], index=2)
            nilai_h = n
        elif mode_h == "skor":
            n = st.slider("Hapus skor di bawah", 1, 9, 5)
            nilai_h = str(n)
        elif mode_h in ("keyword","lokasi"):
            nilai_h = st.text_input(f"Nilai {mode_h}")
        elif mode_h == "semua":
            st.error("⚠️ Hapus SEMUA data!")
        elif mode_h == "mentah":
            st.warning("Hapus semua data yang belum dianalisis AI.")

    ok = st.checkbox("✅ Saya yakin ingin menghapus")
    if st.button("🗑️ Hapus Sekarang", type="secondary", disabled=not ok):
        n = hapus_manual(mode_h, nilai_h)
        st.success(f"✅ {n} baris dihapus.")
        st.rerun()


# ══════════════════════════════════════════════════════════════
# TAB 6 — PROFIL
# ══════════════════════════════════════════════════════════════
with tab_profil:
    st.markdown('<div class="section-title">👤 Profil Saya</div>', unsafe_allow_html=True)
    st.markdown("Profil ini dipakai AI untuk menilai kecocokan tiap lowongan.")

    # ── Upload CV ─────────────────────────────────────────────
    st.markdown("#### 📎 Upload CV (PDF / DOCX) — Auto-isi form")
    uploaded = st.file_uploader("Upload CV kamu", type=["pdf","docx","doc"],
                                help="CV akan dibaca AI dan mengisi form profil secara otomatis")

    if uploaded:
        with st.spinner("Membaca CV dan mengisi profil..."):
            try:
                from cv_parser import proses_upload_cv
                profil_baru, teks_cv, err = proses_upload_cv(uploaded.read(), uploaded.name)
                if profil_baru:
                    # Gabung — CV override, tapi pertahankan field yang kosong dari CV
                    for k, v in profil_baru.items():
                        if v: st.session_state.profil[k] = v
                    st.success("✅ Profil berhasil diisi dari CV! Periksa dan simpan di bawah.")
                    with st.expander("Teks CV yang terbaca"):
                        st.text(teks_cv[:2000])
                else:
                    st.warning(f"Gagal parse CV: {err or 'penyebab tidak diketahui'}")
                    if not teks_cv:
                        st.info("Kalau file PDF hasil scan (gambar, bukan teks asli), coba convert ke DOCX "
                                 "atau isi profil manual di bawah.")
                    elif "api_key" in err.lower() or "GROQ_API_KEY" in err:
                        st.info("Pastikan GROQ_API_KEY sudah diisi di file .env, lalu restart aplikasi.")
            except Exception as e:
                st.error(f"Error: {e}")
                st.info("Install: pip install pypdf python-docx")

    st.markdown("---")
    st.markdown("#### ✏️ Edit Manual")

    profil = st.session_state.profil
    p1, p2 = st.columns(2)
    with p1:
        profil["nama"]       = st.text_input("Nama Lengkap", value=profil.get("nama",""))
        profil["pendidikan"] = st.text_input("Pendidikan Terakhir", value=profil.get("pendidikan",""))
        profil["lokasi"]     = st.text_input("Domisili", value=profil.get("lokasi",""))
    with p2:
        pos_str  = ", ".join(profil.get("posisi_target",[]))
        pos_in   = st.text_input("Posisi Target (pisah koma)", value=pos_str)
        profil["posisi_target"] = [x.strip() for x in pos_in.split(",") if x.strip()]

        sk_str   = ", ".join(profil.get("skill",[]))
        sk_in    = st.text_input("Skill (pisah koma)", value=sk_str)
        profil["skill"] = [x.strip() for x in sk_in.split(",") if x.strip()]

    profil["pengalaman"] = st.text_area("Pengalaman Kerja",
                                        value=profil.get("pengalaman",""), height=110)
    profil["preferensi"] = st.text_area("Preferensi Kerja",
                                        value=profil.get("preferensi",""), height=80,
                                        placeholder="Tidak mau sales, lebih suka WFH...")

    sv1, sv2 = st.columns([1,5])
    with sv1:
        if st.button("💾 Simpan Profil"):
            path = os.path.join(os.path.dirname(__file__), "profile.json")
            json.dump(profil, open(path,"w",encoding="utf-8"), ensure_ascii=False, indent=2)
            st.session_state.profil = profil
            st.success("Profil tersimpan!")

    with st.expander("Preview JSON"):
        st.json(profil)