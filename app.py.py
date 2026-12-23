import io
import re
import textwrap
from datetime import datetime
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import pytesseract

st.set_page_config(page_title="Split Bill", page_icon="🎀", layout="centered")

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


def baca_struk_ocr(image, default_owners):
    """Membaca teks struk secara lokal menggunakan Tesseract OCR (tanpa AI/API key)."""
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
        "title": "RINGKASAN SPLIT BILL",
        "subtitle": datetime.now().strftime("%d %B %Y"),
        "items": items,
        "ongkir": ongkir,
        "biaya_lain": biaya_lain,
        "diskon_makanan": diskon_makanan,
        "diskon_ongkir": diskon_ongkir,
    }, raw_text


def create_summary_png(
    title,
    subtitle,
    rows,
    diskon_label,
    total_asli,
    total_diskon,
    total_subtotal,
    total_ongkir_net,
    grand_total,
    payer,
    ongkir_raw,
    biaya_lain,
    diskon_ongkir,
    ongkir_per_orang,
):
    width = 1400
    margin_x = 34
    table_w = width - (margin_x * 2)

    col_widths = [150, 352, 160, 160, 160, 170, 180]
    col_x = [margin_x]
    for w in col_widths:
        col_x.append(col_x[-1] + w)

    f_title = get_font(34, bold=True)
    f_sub = get_font(19, bold=False)
    f_head = get_font(19, bold=True)
    f_cell = get_font(19, bold=False)
    f_cell_b = get_font(19, bold=True)
    f_box_t = get_font(20, bold=True)
    f_box_val = get_font(22, bold=True)
    f_note = get_font(17, bold=False)

    row_heights = []
    wrapped_items = []
    for r in rows:
        lines = []
        for item_name in r["pesanan"]:
            lines.extend(textwrap.wrap(item_name, width=28) or [item_name])
        if not lines:
            lines = ["-"]
        wrapped_items.append(lines)
        h = max(84, 34 + len(lines) * 26)
        row_heights.append(h)

    header_block_h = 155
    table_head_h = 74
    total_row_h = 68
    footer_gap = 28
    footer_h = 110
    bottom_pad = 34

    total_table_h = table_head_h + sum(row_heights) + total_row_h
    height = header_block_h + total_table_h + footer_gap + footer_h + bottom_pad

    img = Image.new("RGB", (width, height), "#FDF3F7")
    draw = ImageDraw.Draw(img)

    # Judul & subjudul
    draw.text((margin_x, 38), (title or "RINGKASAN SPLIT BILL").upper(), fill="#8B1248", font=f_title)
    draw.text((margin_x, 90), subtitle, fill="#7D4A61", font=f_sub)

    # Header Tabel
    y = header_block_h
    draw.rectangle([margin_x, y, margin_x + table_w, y + table_head_h], fill="#A3165B")
    headers = [
        "Nama",
        "Pesanan",
        "Harga Asli",
        diskon_label,
        "Subtotal",
        "Ongkir & Lain",
        "Total Bayar",
    ]
    for i, h_text in enumerate(headers):
        cx = col_x[i] + col_widths[i] // 2
        cy = y + table_head_h // 2
        draw.text((cx, cy), h_text, fill="#FFFFFF", font=f_head, anchor="mm")
        if i > 0:
            draw.line([col_x[i], y, col_x[i], y + table_head_h], fill="#C94A82", width=1)

    y += table_head_h

    # Baris Data per Orang
    for idx, r in enumerate(rows):
        rh = row_heights[idx]
        bg = "#FFFFFF" if idx % 2 == 0 else "#FFF7FA"
        draw.rectangle([margin_x, y, margin_x + table_w, y + rh], fill=bg)

        draw.line([margin_x, y + rh, margin_x + table_w, y + rh], fill="#F1C7D9", width=1)
        for i in range(1, len(col_widths)):
            draw.line([col_x[i], y, col_x[i], y + rh], fill="#F1C7D9", width=1)

        mid_y = y + rh // 2

        draw.text((col_x[0] + col_widths[0] // 2, mid_y), r["nama"], fill="#5D223E", font=f_cell, anchor="mm")

        lines = wrapped_items[idx]
        text_block_h = len(lines) * 26
        start_ty = y + (rh - text_block_h) // 2
        for l_i, line in enumerate(lines):
            draw.text((col_x[1] + 20, start_ty + l_i * 26), line, fill="#3D2230", font=f_cell)

        pad_r = 22
        draw.text((col_x[2] + col_widths[2] - pad_r, mid_y), fmt_rp(r["harga_asli"]), fill="#3D2230", font=f_cell, anchor="rm")
        draw.text((col_x[3] + col_widths[3] - pad_r, mid_y), fmt_rp(r["diskon"], neg=True), fill="#3D2230", font=f_cell, anchor="rm")
        draw.text((col_x[4] + col_widths[4] - pad_r, mid_y), fmt_rp(r["subtotal"]), fill="#3D2230", font=f_cell, anchor="rm")
        draw.text((col_x[5] + col_widths[5] - pad_r, mid_y), fmt_rp(r["ongkir"]), fill="#3D2230", font=f_cell, anchor="rm")
        draw.text((col_x[6] + col_widths[6] - pad_r, mid_y), fmt_rp(r["total"]), fill="#8B1248", font=f_cell_b, anchor="rm")

        y += rh

    # Baris Total
    draw.rectangle([margin_x, y, margin_x + table_w, y + total_row_h], fill="#FCE2EC")
    mid_ty = y + total_row_h // 2
    draw.text((col_x[0] + col_widths[0] // 2, mid_ty), "Total", fill="#5D223E", font=f_cell_b, anchor="mm")

    pad_r = 22
    draw.text((col_x[2] + col_widths[2] - pad_r, mid_ty), fmt_rp(total_asli), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[3] + col_widths[3] - pad_r, mid_ty), fmt_rp(total_diskon, neg=True), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[4] + col_widths[4] - pad_r, mid_ty), fmt_rp(total_subtotal), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[5] + col_widths[5] - pad_r, mid_ty), fmt_rp(total_ongkir_net), fill="#5D223E", font=f_cell_b, anchor="rm")
    draw.text((col_x[6] + col_widths[6] - pad_r, mid_ty), fmt_rp(grand_total), fill="#8B1248", font=f_cell_b, anchor="rm")

    draw.rectangle(
        [margin_x, header_block_h, margin_x + table_w, y + total_row_h],
        outline="#D97AA4",
        width=2,
    )
    for i in range(1, len(col_widths)):
        draw.line([col_x[i], y, col_x[i], y + total_row_h], fill="#F1C7D9", width=1)

    # Kotak Rincian Transfer
    fy = y + total_row_h + footer_gap
    draw.rectangle([margin_x, fy, margin_x + table_w, fy + footer_h], fill="#FDF3F7", outline="#E8B2C8", width=2)

    payer_label = payer.upper() if payer else "-"
    draw.text((margin_x + 26, fy + 24), f"RINCIAN TRANSFER KE {payer_label}", fill="#8B1248", font=f_box_t)

    transfer_parts = [f"{r['nama']}: {fmt_rp(r['total'])}" for r in rows if r["nama"].lower() != payer.lower()]
    transfer_line = "   |   ".join(transfer_parts) if transfer_parts else "Belum ada rincian"
    draw.text((margin_x + 26, fy + 62), transfer_line, fill="#8B1248", font=f_box_val)

    net_text = f"Biaya Netto = ({fmt_rp(ongkir_raw)} - {fmt_rp(diskon_ongkir)}) + {fmt_rp(biaya_lain)} = {fmt_rp(total_ongkir_net)}"
    per_org_text = f"(dibagi rata {fmt_rp(ongkir_per_orang)} / orang)"
    draw.text((margin_x + table_w - 26, fy + 56), net_text, fill="#5D223E", font=f_note, anchor="rm")
    draw.text((margin_x + table_w - 26, fy + 80), per_org_text, fill="#5D223E", font=f_note, anchor="rm")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


# --- START APP ---
st.title("🎀 Kalkulator Split Bill 🎀")

if "bill_data" not in st.session_state:
    st.session_state["bill_data"] = {
        "title": "",
        "subtitle": "",
        "items": [],
        "ongkir": 0,
        "biaya_lain": 0,
        "diskon_makanan": 0,
        "diskon_ongkir": 0,
    }

# 1. Input Orang & Penanggung Bayar
st.subheader("1. Siapa Aja?")
people_input = st.text_input(
    "Nama (pisahkan dengan koma)",
    value="",
    placeholder="Contoh: X, Y, Z",
)
people = [p.strip() for p in people_input.split(",") if p.strip()]
payer = st.selectbox("Siapa yang talangin?", people, index=0) if people else ""

# 2. Scan Struk dengan OCR (Tanpa AI / Tanpa API Key)
st.subheader("2. Scan Struk")
input_mode = st.radio("Pilih metode:", ["Upload Foto", "Kamera"], horizontal=True)

image = None
if input_mode == "Upload Foto":
    uploaded_file = st.file_uploader("Upload struk (JPG/PNG)", type=["jpg", "jpeg", "png"])
    if uploaded_file:
        image = Image.open(uploaded_file)
else:
    camera_file = st.camera_input("Foto struk")
    if camera_file:
        image = Image.open(camera_file)

if image:
    st.image(image, use_container_width=True)
    if st.button("Baca Struk"):
        with st.spinner("Sedang membaca teks struk..."):
            try:
                parsed, raw_text = baca_struk_ocr(image, people)
                st.session_state["bill_data"] = parsed
                st.session_state["raw_ocr_text"] = raw_text
                if parsed["items"]:
                    st.success(f"Berhasil membaca {len(parsed['items'])} item! Cek dan sesuaikan di bawah ya.")
                else:
                    st.warning("Belum ada item harga yang terdeteksi otomatis. Cek teks mentah di bawah atau tambah item manual.")
            except Exception as e:
                st.error(f"Gagal membaca struk: {e}")

if "raw_ocr_text" in st.session_state and st.session_state["raw_ocr_text"]:
    with st.expander("📄 Lihat Teks Mentah Hasil Scan"):
        st.text(st.session_state["raw_ocr_text"])

data = st.session_state["bill_data"]

with st.expander("Edit Judul & Info Transaksi"):
    data["title"] = st.text_input("Judul Gambar", value=data.get("title", ""), placeholder="Contoh: RINGKASAN SPLIT BILL GOFOOD")
    data["subtitle"] = st.text_input("Subjudul (Tanggal | ID | Resto)", value=data.get("subtitle", ""), placeholder="Contoh: Rabu, 23 Des 2026 | ID | Nama Toko")

# 3. Pilih Menu Punya Siapa (Bisa Edit Nama & Harga Langsung)
st.subheader("3. Pilih Menu Ini Punya Siapa")

with st.expander("Tambah Item Manual"):
    c1, c2, c3 = st.columns([3, 1, 2])
    new_name = c1.text_input("Nama item", key="new_name")
    new_qty = c2.number_input("Qty", min_value=1, value=1, key="new_qty")
    new_price = c3.number_input("Harga Asli (Rp)", min_value=0, value=0, step=1000, key="new_price")
    new_owners = st.multiselect(
        "Menu ini punya siapa?",
        people,
        default=people[:1] if people else [],
        key="new_owners",
    )
    if st.button("Tambah Item"):
        if new_name and new_price > 0 and new_owners:
            data["items"].append({
                "name": new_name,
                "qty": int(new_qty),
                "price": float(new_price),
                "owners": new_owners,
            })
            st.rerun()

if not data["items"]:
    st.info("Belum ada item. Upload struk atau tambah item manual di atas.")

items_to_delete = []
user_items = {p: [] for p in people}
user_harga_asli = {p: 0.0 for p in people}

for i, item in enumerate(data["items"]):
    col1, col2, col3, col4 = st.columns([3.5, 2, 2.7, 0.8])

    edited_name = col1.text_input(
        "Nama menu",
        value=item["name"],
        key=f"name_{i}",
        label_visibility="collapsed",
    )
    item["name"] = edited_name

    edited_price = col2.number_input(
        "Harga",
        min_value=0,
        value=int(item["price"]),
        step=1000,
        key=f"price_{i}",
        label_visibility="collapsed",
    )
    item["price"] = float(edited_price)

    default_own = [o for o in item.get("owners", []) if o in people]
    selected = col3.multiselect(
        "Punya siapa?",
        people,
        default=default_own,
        key=f"owner_{i}",
        label_visibility="collapsed",
    )
    item["owners"] = selected

    if col4.button("🗑️", key=f"del_{i}"):
        items_to_delete.append(i)

    if selected:
        share = item["price"] / len(selected)
        label_item = item["name"] if len(selected) == 1 else f"{item['name']} (1/{len(selected)})"
        for p in selected:
            user_harga_asli[p] += share
            user_items[p].append(label_item)

if items_to_delete:
    for idx in sorted(items_to_delete, reverse=True):
        data["items"].pop(idx)
    st.rerun()

total_asli = sum(user_harga_asli.values())

# 4. Pengaturan Diskon Makanan & Ongkir
st.subheader("4. Diskon, Ongkir & Biaya Lain")

st.markdown("**1) Diskon Makanan (hanya memotong harga makanan)**")
tipe_diskon = st.radio(
    "Jenis diskon makanan:",
    ["Persen dengan Maksimal (%)", "Nominal Tetap (Rp)"],
    horizontal=True,
)
if tipe_diskon == "Nominal Tetap (Rp)":
    total_diskon = st.number_input(
        "Total Diskon Makanan (Rp)",
        min_value=0,
        value=int(data.get("diskon_makanan", 0)),
        step=1000,
    )
    diskon_label = "Diskon"
else:
    cd1, cd2 = st.columns(2)
    persen_diskon = cd1.number_input("Persentase Diskon (%)", min_value=0, max_value=100, value=0)
    maks_diskon = cd2.number_input("Maksimal Potongan (Rp, 0 = tanpa batas)", min_value=0, value=0, step=1000)
    hitung_persen = total_asli * (persen_diskon / 100)
    total_diskon = min(hitung_persen, maks_diskon) if maks_diskon > 0 else hitung_persen
    diskon_label = f"Diskon ({persen_diskon}%)" if persen_diskon > 0 else "Diskon"
    st.caption(f"Diskon makanan terpakai: **{fmt_rp(total_diskon)}**")

st.markdown("**2) Ongkir, Diskon Ongkir & Pajak/Biaya Lain**")
co1, co2, co3 = st.columns(3)
ongkir_raw = co1.number_input("Ongkir Asli (Rp)", min_value=0, value=int(data.get("ongkir", 0)), step=1000)
diskon_ongkir = co2.number_input("Diskon Ongkir (Rp)", min_value=0, value=int(data.get("diskon_ongkir", 0)), step=1000)
biaya_lain = co3.number_input("Pajak / Biaya Lain (Rp)", min_value=0, value=int(data.get("biaya_lain", 0)), step=1000)

ongkir_bersih = max(ongkir_raw - diskon_ongkir, 0)
total_ongkir_net = ongkir_bersih + biaya_lain
ongkir_per_orang = total_ongkir_net / len(people) if len(people) > 0 else 0

st.caption(
    f"Ongkir Bersih = {fmt_rp(ongkir_raw)} - {fmt_rp(diskon_ongkir)} = **{fmt_rp(ongkir_bersih)}** | "
    f"Total Ongkir & Pajak = {fmt_rp(ongkir_bersih)} + {fmt_rp(biaya_lain)} = **{fmt_rp(total_ongkir_net)}** "
    f"(dibagi rata **{fmt_rp(ongkir_per_orang)} / orang**)"
)

# 5. Generate & Download PNG
st.subheader("5. Hasil")

if not people:
    st.info("Isi nama peserta di bagian 1 dulu untuk melihat preview tabel PNG.")
else:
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

    png_buffer = create_summary_png(
        title=data.get("title", ""),
        subtitle=data.get("subtitle", ""),
        rows=rows,
        diskon_label=diskon_label,
        total_asli=total_asli,
        total_diskon=total_diskon,
        total_subtotal=total_subtotal,
        total_ongkir_net=total_ongkir_net,
        grand_total=grand_total,
        payer=payer,
        ongkir_raw=ongkir_raw,
        biaya_lain=biaya_lain,
        diskon_ongkir=diskon_ongkir,
        ongkir_per_orang=ongkir_per_orang,
    )

    st.image(png_buffer, caption="Preview Ringkasan Split Bill", use_container_width=True)
    st.download_button(
        label="⬇️ Download Ringkasan (PNG)",
        data=png_buffer,
        file_name="ringkasan-split-bill.png",
        mime="image/png",
    )
