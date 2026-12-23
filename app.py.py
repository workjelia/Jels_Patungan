import io
import re
import textwrap
from datetime import datetime
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import pytesseract

st.set_page_config(page_title="Split Bill Multi-Bill", page_icon="🎀", layout="centered")

# Custom CSS serba pink
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #FFF5F8 0%, #FFE6F0 100%);
    }
    h1, h2, h3 {
        color: #A3165B !important;
    }
    .stButton > button {
        background-color: #C2185B;
        color: white;
        border: none;
        border-radius: 10px;
        font-weight: 600;
    }
    .stButton > button:hover {
        background-color: #8E1148;
        color: white;
    }
    .stDownloadButton > button {
        background-color: #A3165B;
        color: white;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        width: 100%;
        padding: 0.7rem 1rem;
    }
    .stDownloadButton > button:hover {
        background-color: #7B0D3F;
        color: white;
    }
    div[data-testid="stExpander"] {
        background-color: #FFF0F5;
        border: 1px solid #F3C4D7;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_rp(val, neg=False):
    n = int(round(abs(val)))
    s = f"Rp{n:,}".replace(",", ".")
    return f"-{s}" if neg and n > 0 else s


def get_font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def make_empty_bill(index=1, default_payer=""):
    return {
        "title": f"BILL {index}",
        "subtitle": "",
        "payer": default_payer,
        "items": [],
        "tipe_diskon": "Persen dengan Maksimal (%)",
        "diskon_makanan": 0,
        "persen_diskon": 0,
        "maks_diskon": 0,
        "ongkir": 0,
        "diskon_ongkir": 0,
        "biaya_lain": 0,
        "raw_ocr_text": "",
    }


def baca_struk_ocr(image, default_owners):
    gray = image.convert("L")
    raw_text = pytesseract.image_to_string(gray)

    items = []
    ongkir = 0
    biaya_lain = 0
    diskon_makanan = 0
    diskon_ongkir = 0

    for line in raw_text.split("\n"):
        line = line.strip()
        if not line:
            continue

        match = re.search(r"(.+?)\s+(?:-?\s*)?(?:Rp\.?\s*)?(\d{1,3}(?:[.,]\d{3})+|\d{4,})$", line)
        if not match:
            continue

        name = match.group(1).strip(" :-•*")
        price_str = match.group(2).replace(".", "").replace(",", "")
        try:
            price = int(price_str)
        except ValueError:
            continue

        if price < 100 or len(name) < 2:
            continue

        low = name.lower()

        if any(k in low for k in ["diskon ongkir", "promo ongkir", "voucher ongkir"]):
            diskon_ongkir += price
        elif any(k in low for k in ["ongkir", "biaya antar", "pengiriman", "delivery"]):
            ongkir += price
        elif any(k in low for k in ["diskon", "promo", "voucher", "potongan"]):
            diskon_makanan += price
        elif any(k in low for k in ["pajak", "pb1", "ppn", "tax", "service", "biaya layanan", "biaya aplikasi", "biaya kemasan", "biaya lain"]):
            biaya_lain += price
        elif any(k in low for k in ["total", "subtotal", "tunai", "kembali", "kembalian", "bayar", "qris", "gopay", "ovo", "dana", "saldo"]):
            continue
        else:
            items.append({
                "name": name,
                "qty": 1,
                "price": float(price),
                "owners": default_owners[:1] if default_owners else [],
            })

    return {
        "items": items,
        "ongkir": ongkir,
        "biaya_lain": biaya_lain,
        "diskon_makanan": diskon_makanan,
        "diskon_ongkir": diskon_ongkir,
        "raw_ocr_text": raw_text,
    }


def calculate_bill(bill, people):
    user_items = {p: [] for p in people}
    user_harga_asli = {p: 0.0 for p in people}

    for item in bill["items"]:
        selected = [o for o in item.get("owners", []) if o in people]
        if selected:
            share = item["price"] / len(selected)
            label_item = item["name"] if len(selected) == 1 else f"{item['name']} (1/{len(selected)})"
            for p in selected:
                user_harga_asli[p] += share
                user_items[p].append(label_item)

    total_asli = sum(user_harga_asli.values())

    if bill["tipe_diskon"] == "Nominal Tetap (Rp)":
        total_diskon = bill["diskon_makanan"]
        diskon_label = "Diskon"
    else:
        hitung_persen = total_asli * (bill["persen_diskon"] / 100)
        total_diskon = min(hitung_persen, bill["maks_diskon"]) if bill["maks_diskon"] > 0 else hitung_persen
        diskon_label = f"Diskon ({bill['persen_diskon']}%)" if bill["persen_diskon"] > 0 else "Diskon"

    ongkir_bersih = max(bill["ongkir"] - bill["diskon_ongkir"], 0)
    total_ongkir_net = ongkir_bersih + bill["biaya_lain"]
    ongkir_per_orang = total_ongkir_net / len(people) if len(people) > 0 else 0

    rows = []
    for p in people:
        h_asli = user_harga_asli[p]
        d_porsi = (h_asli / total_asli) * total_diskon if total_asli > 0 else 0
        sub = max(h_asli - d_porsi, 0)
        tot = sub + ongkir_per_orang
        rows.append({
            "nama": p,
            "pesanan": user_items[p],
            "harga_asli": h_asli,
            "diskon": d_porsi,
            "subtotal": sub,
            "ongkir": ongkir_per_orang,
            "total": tot,
        })

    total_subtotal = max(total_asli - total_diskon, 0)
    grand_total = total_subtotal + total_ongkir_net

    return {
        "rows": rows,
        "diskon_label": diskon_label,
        "total_asli": total_asli,
        "total_diskon": total_diskon,
        "total_subtotal": total_subtotal,
        "ongkir_bersih": ongkir_bersih,
        "total_ongkir_net": total_ongkir_net,
        "ongkir_per_orang": ongkir_per_orang,
        "grand_total": grand_total,
    }


def calculate_settlement(bills_results, bills, people):
    """Hitung siapa transfer ke siapa secara bersih (saling potong utang antar teman)."""
    paid = {p: 0.0 for p in people}
    owed = {p: 0.0 for p in people}

    for bill, res in zip(bills, bills_results):
        payer = bill.get("payer", "")
        if payer in paid:
            paid[payer] += res["grand_total"]
        for r in res["rows"]:
            owed[r["nama"]] += r["total"]

    # net > 0 artinya orang ini harus MENERIMA uang; net < 0 artinya harus TRANSFER
    net = {p: paid[p] - owed[p] for p in people}

    debtors = [[p, -val] for p, val in net.items() if val < -1]
    creditors = [[p, val] for p, val in net.items() if val > 1]

    transfers = []
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        d_name, d_amt = debtors[i]
        c_name, c_amt = creditors[j]
        pay_amt = min(d_amt, c_amt)
        transfers.append((d_name, c_name, pay_amt))
        debtors[i][1] -= pay_amt
        creditors[j][1] -= pay_amt
        if debtors[i][1] <= 1:
            i += 1
        if creditors[j][1] <= 1:
            j += 1

    return paid, owed, net, transfers


def create_combined_png(session_title, bills, bills_results, people):
    paid, owed, net, transfers = calculate_settlement(bills_results, bills, people)

    width = 1400
    margin_x = 34
    table_w = width - (margin_x * 2)

    f_title = get_font(34, bold=True)
    f_sub = get_font(19, bold=False)
    f_head = get_font(19, bold=True)
    f_cell = get_font(19, bold=False)
    f_cell_b = get_font(19, bold=True)
    f_box_t = get_font(22, bold=True)
    f_box_val = get_font(21, bold=True)

    # Tinggi area dinamis
    header_h = 140
    bill_cols_h = 64
    row_h = 58
    summary_section_h = bill_cols_h + (len(people) * row_h) + row_h
    transfer_box_h = max(120, 75 + len(transfers) * 38)
    bill_list_h = 55 + len(bills) * 32
    height = header_h + bill_list_h + 24 + summary_section_h + 30 + transfer_box_h + 40

    img = Image.new("RGB", (width, height), "#FDF3F7")
    draw = ImageDraw.Draw(img)

    # Judul
    draw.text((margin_x, 36), (session_title or "RINGKASAN GABUNGAN SPLIT BILL").upper(), fill="#8B1248", font=f_title)
    total_all = sum(r["grand_total"] for r in bills_results)
    draw.text((margin_x, 86), f"Total {len(bills)} Bill  |  Grand Total: {fmt_rp(total_all)}", fill="#7D4A61", font=f_sub)

    # Daftar Bill singkat
    y = header_h
    draw.text((margin_x, y), "Daftar Bill:", fill="#8B1248", font=f_cell_b)
    y += 30
    for idx, (b, r) in enumerate(zip(bills, bills_results)):
        info = f"{idx + 1}. {b['title'] or f'Bill {idx + 1}'} — {fmt_rp(r['grand_total'])} (ditalangin {b['payer'] or '-'})"
        draw.text((margin_x + 12, y), info, fill="#3D2230", font=f_sub)
        y += 32

    y += 24

    # Tabel Rekap per Orang
    col_widths = [240, 360, 360, 372]
    col_x = [margin_x]
    for w in col_widths:
        col_x.append(col_x[-1] + w)

    table_top = y
    draw.rectangle([margin_x, y, margin_x + table_w, y + bill_cols_h], fill="#A3165B")
    headers = ["Nama", "Total Pesanan", "Sudah Talangin", "Status Akhir"]
    for i, h_text in enumerate(headers):
        cx = col_x[i] + col_widths[i] // 2
        cy = y + bill_cols_h // 2
        draw.text((cx, cy), h_text, fill="#FFFFFF", font=f_head, anchor="mm")
        if i > 0:
            draw.line([col_x[i], y, col_x[i], y + bill_cols_h], fill="#C94A82", width=1)

    y += bill_cols_h
    for idx, p in enumerate(people):
        bg = "#FFFFFF" if idx % 2 == 0 else "#FFF7FA"
        draw.rectangle([margin_x, y, margin_x + table_w, y + row_h], fill=bg)
        draw.line([margin_x, y + row_h, margin_x + table_w, y + row_h], fill="#F1C7D9", width=1)
        for i in range(1, len(col_widths)):
            draw.line([col_x[i], y, col_x[i], y + row_h], fill="#F1C7D9", width=1)

        mid_y = y + row_h // 2
        draw.text((col_x[0] + col_widths[0] // 2, mid_y), p, fill="#5D223E", font=f_cell_b, anchor="mm")
        draw.text((col_x[1] + col_widths[1] - 24, mid_y), fmt_rp(owed[p]), fill="#3D2230", font=f_cell, anchor="rm")
        draw.text((col_x[2] + col_widths[2] - 24, mid_y), fmt_rp(paid[p]), fill="#3D2230", font=f_cell, anchor="rm")

        n_val = net[p]
        if n_val > 1:
            st_text = f"Terima {fmt_rp(n_val)}"
            st_col = "#1B7A43"
        elif n_val < -1:
            st_text = f"Transfer {fmt_rp(-n_val)}"
            st_col = "#B01E56"
        else:
            st_text = "Lunas (Rp0)"
            st_col = "#5D223E"
        draw.text((col_x[3] + col_widths[3] - 24, mid_y), st_text, fill=st_col, font=f_cell_b, anchor="rm")
        y += row_h

    # Baris Total
    draw.rectangle([margin_x, y, margin_x + table_w, y + row_h], fill="#FCE2EC")
    mid_ty = y + row_h // 2
    draw.text((col_x[0] + col_widths[0] // 2, mid_ty), "Total", fill="#5D223E", font=f_cell_b, anchor="mm")
    draw.text((col_x[1] + col_widths[1] - 24, mid_ty), fmt_rp(sum(owed.values())), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[2] + col_widths[2] - 24, mid_ty), fmt_rp(sum(paid.values())), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[3] + col_widths[3] - 24, mid_ty), "-", fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.rectangle([margin_x, table_top, margin_x + table_w, y + row_h], outline="#D97AA4", width=2)

    # Kotak Rincian Transfer Bersih
    fy = y + row_h + 30
    draw.rectangle([margin_x, fy, margin_x + table_w, fy + transfer_box_h], fill="#FDF3F7", outline="#E8B2C8", width=2)
    draw.text((margin_x + 26, fy + 22), "RINGKASAN TRANSFER (OTOMATIS POTONG UTANG)", fill="#8B1248", font=f_box_t)

    ty = fy + 64
    if not transfers:
        draw.text((margin_x + 26, ty), "Semua sudah lunas, tidak ada yang perlu transfer!", fill="#5D223E", font=f_box_val)
    else:
        for d_name, c_name, amt in transfers:
            draw.text((margin_x + 26, ty), f"•  {d_name}  →  {c_name}  :  {fmt_rp(amt)}", fill="#8B1248", font=f_box_val)
            ty += 38

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


# --- START APP ---
st.title("🎀 Kalkulator Split Bill Multi-Bill 🎀")

if "bills" not in st.session_state:
    st.session_state["bills"] = [make_empty_bill(1)]

# 1. Input Orang sekali di awal
st.subheader("1. Siapa Aja yang Ikut Nongkrong?")
people_input = st.text_input(
    "Nama (pisahkan dengan koma)",
    value="",
    placeholder="Contoh: JEL, ANGEL, GEL",
)
people = [p.strip() for p in people_input.split(",") if p.strip()]

session_title = st.text_input(
    "Judul Sesi Nongkrong (untuk PNG gabungan)",
    value="",
    placeholder="Contoh: NONGKRONG SABTU, 23 DES 2026",
)

# 2. Tambah / Kelola Banyak Bill
st.subheader("2. Daftar Bill")
col_btn1, col_btn2 = st.columns([1, 1])
if col_btn1.button("➕ Tambah Bill Baru"):
    new_idx = len(st.session_state["bills"]) + 1
    st.session_state["bills"].append(make_empty_bill(new_idx, people[0] if people else ""))
    st.rerun()

if len(st.session_state["bills"]) > 1:
    if col_btn2.button("🗑️ Hapus Bill Terakhir"):
        st.session_state["bills"].pop()
        st.rerun()

bills = st.session_state["bills"]
tab_labels = [b["title"] or f"Bill {i + 1}" for i, b in enumerate(bills)]
tabs = st.tabs(tab_labels)

bills_results = []

for b_idx, (tab, bill) in enumerate(zip(tabs, bills)):
    with tab:
        # Info Bill & Payer
        ci1, ci2 = st.columns([2, 1])
        bill["title"] = ci1.text_input("Nama Bill / Tempat", value=bill["title"], key=f"b_{b_idx}_title", placeholder="Contoh: Kopi Kenangan")
        if people:
            default_p_idx = people.index(bill["payer"]) if bill["payer"] in people else 0
            bill["payer"] = ci2.selectbox("Ditalangin oleh?", people, index=default_p_idx, key=f"b_{b_idx}_payer")
        else:
            bill["payer"] = ""

        bill["subtitle"] = st.text_input("Catatan / Tanggal (opsional)", value=bill["subtitle"], key=f"b_{b_idx}_sub")

        # Scan Struk OCR per Bill
        with st.expander(f"📷 Scan Struk OCR — {bill['title'] or f'Bill {b_idx + 1}'}"):
            input_mode = st.radio("Metode:", ["Upload Foto", "Kamera"], horizontal=True, key=f"b_{b_idx}_mode")
            image = None
            if input_mode == "Upload Foto":
                up = st.file_uploader("Upload struk (JPG/PNG)", type=["jpg", "jpeg", "png"], key=f"b_{b_idx}_up")
                if up:
                    image = Image.open(up)
            else:
                cam = st.camera_input("Foto struk", key=f"b_{b_idx}_cam")
                if cam:
                    image = Image.open(cam)

            if image:
                st.image(image, use_container_width=True)
                if st.button("Baca Struk", key=f"b_{b_idx}_scan"):
                    with st.spinner("Membaca teks struk..."):
                        try:
                            parsed = baca_struk_ocr(image, people)
                            bill["items"] = parsed["items"]
                            bill["ongkir"] = parsed["ongkir"]
                            bill["biaya_lain"] = parsed["biaya_lain"]
                            bill["diskon_makanan"] = parsed["diskon_makanan"]
                            bill["diskon_ongkir"] = parsed["diskon_ongkir"]
                            bill["raw_ocr_text"] = parsed["raw_ocr_text"]
                            st.success(f"Berhasil membaca {len(parsed['items'])} item!")
                        except Exception as e:
                            st.error(f"Gagal membaca struk: {e}")

            if bill["raw_ocr_text"]:
                st.text_area("Teks Mentah OCR", value=bill["raw_ocr_text"], height=120, key=f"b_{b_idx}_raw")

        # Tambah Item Manual
        with st.expander("➕ Tambah Item Manual"):
            c1, c2, c3 = st.columns([3, 1, 2])
            new_name = c1.text_input("Nama item", key=f"b_{b_idx}_new_name")
            new_qty = c2.number_input("Qty", min_value=1, value=1, key=f"b_{b_idx}_new_qty")
            new_price = c3.number_input("Harga Asli (Rp)", min_value=0, value=0, step=1000, key=f"b_{b_idx}_new_price")
            new_owners = st.multiselect(
                "Menu ini punya siapa?",
                people,
                default=people[:1] if people else [],
                key=f"b_{b_idx}_new_owners",
            )
            if st.button("Tambah Item", key=f"b_{b_idx}_add"):
                if new_name and new_price > 0 and new_owners:
                    bill["items"].append({
                        "name": new_name,
                        "qty": int(new_qty),
                        "price": float(new_price),
                        "owners": new_owners,
                    })
                    st.rerun()

        # Edit item langsung
        if not bill["items"]:
            st.info("Belum ada item di bill ini.")

        items_to_del = []
        for i, item in enumerate(bill["items"]):
            col1, col2, col3, col4 = st.columns([3.5, 2, 2.7, 0.8])
            item["name"] = col1.text_input(
                "Nama menu", value=item["name"], key=f"b_{b_idx}_name_{i}", label_visibility="collapsed"
            )
            item["price"] = float(col2.number_input(
                "Harga", min_value=0, value=int(item["price"]), step=1000, key=f"b_{b_idx}_price_{i}", label_visibility="collapsed"
            ))
            default_own = [o for o in item.get("owners", []) if o in people]
            item["owners"] = col3.multiselect(
                "Punya siapa?", people, default=default_own, key=f"b_{b_idx}_own_{i}", label_visibility="collapsed"
            )
            if col4.button("🗑️", key=f"b_{b_idx}_del_{i}"):
                items_to_del.append(i)

        if items_to_del:
            for idx in sorted(items_to_del, reverse=True):
                bill["items"].pop(idx)
            st.rerun()

        # Diskon & Ongkir per Bill
        st.markdown("**Diskon Makanan & Ongkir**")
        bill["tipe_diskon"] = st.radio(
            "Jenis diskon makanan:",
            ["Persen dengan Maksimal (%)", "Nominal Tetap (Rp)"],
            horizontal=True,
            key=f"b_{b_idx}_tdisk",
        )
        if bill["tipe_diskon"] == "Nominal Tetap (Rp)":
            bill["diskon_makanan"] = st.number_input(
                "Total Diskon Makanan (Rp)", min_value=0, value=int(bill["diskon_makanan"]), step=1000, key=f"b_{b_idx}_dm"
            )
        else:
            cd1, cd2 = st.columns(2)
            bill["persen_diskon"] = cd1.number_input("Persentase (%)", min_value=0, max_value=100, value=int(bill["persen_diskon"]), key=f"b_{b_idx}_pd")
            bill["maks_diskon"] = cd2.number_input("Maksimal (Rp, 0 = tanpa batas)", min_value=0, value=int(bill["maks_diskon"]), step=1000, key=f"b_{b_idx}_md")

        co1, co2, co3 = st.columns(3)
        bill["ongkir"] = co1.number_input("Ongkir Asli (Rp)", min_value=0, value=int(bill["ongkir"]), step=1000, key=f"b_{b_idx}_ong")
        bill["diskon_ongkir"] = co2.number_input("Diskon Ongkir (Rp)", min_value=0, value=int(bill["diskon_ongkir"]), step=1000, key=f"b_{b_idx}_dong")
        bill["biaya_lain"] = co3.number_input("Pajak / Biaya Lain (Rp)", min_value=0, value=int(bill["biaya_lain"]), step=1000, key=f"b_{b_idx}_bl")

        res = calculate_bill(bill, people)
        bills_results.append(res)
        st.caption(f"Grand Total **{bill['title'] or f'Bill {b_idx + 1}'}**: **{fmt_rp(res['grand_total'])}**")

# 3. Output Gabungan Semua Bill (PNG)
st.divider()
st.subheader("3. Hasil Gabungan Semua Bill (PNG)")

if not people:
    st.info("Isi nama peserta di bagian 1 dulu untuk melihat preview PNG gabungan.")
else:
    png_buffer = create_combined_png(session_title, bills, bills_results, people)
    st.image(png_buffer, caption="Preview Ringkasan Gabungan Split Bill", use_container_width=True)
    st.download_button(
        label="⬇️ Download Ringkasan Gabungan (PNG)",
        data=png_buffer,
        file_name="ringkasan-split-bill-gabungan.png",
        mime="image/png",
    )
