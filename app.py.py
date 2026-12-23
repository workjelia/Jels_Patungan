import io
import re
import textwrap
from datetime import datetime
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import pytesseract

st.set_page_config(page_title="Split Bill", page_icon="🎀", layout="centered")

# Custom CSS serba pink + watermark web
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
    .watermark-web {
        position: fixed;
        bottom: 14px;
        left: 20px;
        color: #A3165B;
        font-size: 14px;
        font-weight: 500;
        opacity: 0.9;
        z-index: 9999;
        pointer-events: none;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="watermark-web">@jels_cantiq</div>', unsafe_allow_html=True)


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


def make_empty_bill():
    return {
        "title": "",
        "subtitle": "",
        "payer": "",
        "items": [],
        "ongkir": 0,
        "biaya_lain": 0,
        "diskon_makanan": 0,
        "diskon_ongkir": 0,
        "tipe_diskon": "Persen dengan Maksimal (%)",
        "persen_diskon": 0,
        "maks_diskon": 0,
        "raw_ocr_text": "",
    }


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
        "items": items,
        "ongkir": ongkir,
        "biaya_lain": biaya_lain,
        "diskon_makanan": diskon_makanan,
        "diskon_ongkir": diskon_ongkir,
        "raw_ocr_text": raw_text,
    }


def create_combined_png(bills, bills_calc, people):
    width = 1400
    margin_x = 34
    table_w = width - (margin_x * 2)

    # 6 kolom tanpa Subtotal (total lebar = 1332)
    col_widths = [160, 442, 180, 175, 185, 190]
    col_x = [margin_x]
    for w in col_widths:
        col_x.append(col_x[-1] + w)

    f_title = get_font(30, bold=True)
    f_sub = get_font(18, bold=False)
    f_head = get_font(19, bold=True)
    f_cell = get_font(19, bold=False)
    f_cell_b = get_font(19, bold=True)
    f_box_t = get_font(20, bold=True)
    f_box_val = get_font(22, bold=True)
    f_wm = get_font(16, bold=False)

    table_head_h = 66
    total_row_h = 62
    gap_between_bills = 42

    # Siapkan data tata letak untuk tiap bill
    bill_layouts = []
    total_height = 36

    for idx, (b, c) in enumerate(zip(bills, bills_calc)):
        row_heights = []
        wrapped_items = []
        for r in c["rows"]:
            lines = []
            for item_name in r["pesanan"]:
                lines.extend(textwrap.wrap(item_name, width=36) or [item_name])
            if not lines:
                lines = ["-"]
            wrapped_items.append(lines)
            row_heights.append(max(72, 28 + len(lines) * 26))

        bill_header_h = 84
        block_h = bill_header_h + table_head_h + sum(row_heights) + total_row_h
        bill_layouts.append({
            "title": b["title"] or f"Bill {idx + 1}",
            "subtitle": b["subtitle"] or "",
            "payer": b["payer"] or "-",
            "row_heights": row_heights,
            "wrapped_items": wrapped_items,
            "bill_header_h": bill_header_h,
            "block_h": block_h,
        })
        total_height += block_h + gap_between_bills

    # Hitung agregasi total harga per orang (untuk tabel merge)
    total_per_orang = {p: 0.0 for p in people}
    talangin_per_orang = {p: 0.0 for p in people}
    grand_total_all = 0.0

    for b, c in zip(bills, bills_calc):
        grand_total_all += c["grand_total"]
        if b["payer"] in talangin_per_orang:
            talangin_per_orang[b["payer"]] += c["grand_total"]
        for r in c["rows"]:
            total_per_orang[r["nama"]] += r["total"]

    # Hitung transfer bersih antar teman
    net = {p: talangin_per_orang[p] - total_per_orang[p] for p in people}
    debtors = [[p, -v] for p, v in net.items() if v < -1]
    creditors = [[p, v] for p, v in net.items() if v > 1]
    transfers = []
    i_d, i_c = 0, 0
    while i_d < len(debtors) and i_c < len(creditors):
        d_name, d_amt = debtors[i_d]
        c_name, c_amt = creditors[i_c]
        amt = min(d_amt, c_amt)
        transfers.append((d_name, c_name, amt))
        debtors[i_d][1] -= amt
        creditors[i_c][1] -= amt
        if debtors[i_d][1] <= 1:
            i_d += 1
        if creditors[i_c][1] <= 1:
            i_c += 1

    # Tinggi bagian merge (hanya jika ada >1 bill) + kotak rincian transfer + ruang watermark
    merge_row_h = 58
    show_merge = len(bills) > 1
    if show_merge:
        merge_block_h = 62 + table_head_h + (len(people) * merge_row_h) + total_row_h + 30
        total_height += merge_block_h

    footer_h = max(106, 70 + len(transfers) * 34)
    total_height += footer_h + 54

    # Mulai menggambar
    img = Image.new("RGB", (width, total_height), "#FDF3F7")
    draw = ImageDraw.Draw(img)

    y = 36

    # Gambar 1 Bill = 1 Tabel
    for idx, (layout, c) in enumerate(zip(bill_layouts, bills_calc)):
        draw.text((margin_x, y), layout["title"].upper(), fill="#8B1248", font=f_title)
        sub_parts = []
        if layout["subtitle"]:
            sub_parts.append(layout["subtitle"])
        sub_parts.append(f"Ditalangin: {layout['payer']}")
        draw.text((margin_x, y + 42), "  |  ".join(sub_parts), fill="#7D4A61", font=f_sub)

        table_top = y + layout["bill_header_h"]
        curr_y = table_top

        # Header tabel
        draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + table_head_h], fill="#A3165B")
        headers = ["Nama", "Pesanan", "Harga Asli", "Diskon", "Ongkir & Lain", "Total Bayar"]
        for i, h_text in enumerate(headers):
            cx = col_x[i] + col_widths[i] // 2
            cy = curr_y + table_head_h // 2
            draw.text((cx, cy), h_text, fill="#FFFFFF", font=f_head, anchor="mm")
            if i > 0:
                draw.line([col_x[i], curr_y, col_x[i], curr_y + table_head_h], fill="#C94A82", width=1)

        curr_y += table_head_h

        # Baris per orang
        for r_idx, r in enumerate(c["rows"]):
            rh = layout["row_heights"][r_idx]
            bg = "#FFFFFF" if r_idx % 2 == 0 else "#FFF7FA"
            draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + rh], fill=bg)
            draw.line([margin_x, curr_y + rh, margin_x + table_w, curr_y + rh], fill="#F1C7D9", width=1)
            for i in range(1, len(col_widths)):
                draw.line([col_x[i], curr_y, col_x[i], curr_y + rh], fill="#F1C7D9", width=1)

            mid_y = curr_y + rh // 2
            draw.text((col_x[0] + col_widths[0] // 2, mid_y), r["nama"], fill="#5D223E", font=f_cell, anchor="mm")

            lines = layout["wrapped_items"][r_idx]
            text_block_h = len(lines) * 26
            start_ty = curr_y + (rh - text_block_h) // 2
            for l_i, line in enumerate(lines):
                draw.text((col_x[1] + 20, start_ty + l_i * 26), line, fill="#3D2230", font=f_cell)

            pad_r = 22
            draw.text((col_x[2] + col_widths[2] - pad_r, mid_y), fmt_rp(r["harga_asli"]), fill="#3D2230", font=f_cell, anchor="rm")
            draw.text((col_x[3] + col_widths[3] - pad_r, mid_y), fmt_rp(r["diskon"], neg=True), fill="#3D2230", font=f_cell, anchor="rm")
            draw.text((col_x[4] + col_widths[4] - pad_r, mid_y), fmt_rp(r["ongkir"]), fill="#3D2230", font=f_cell, anchor="rm")
            draw.text((col_x[5] + col_widths[5] - pad_r, mid_y), fmt_rp(r["total"]), fill="#8B1248", font=f_cell_b, anchor="rm")

            curr_y += rh

        # Baris Total bill
        draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + total_row_h], fill="#FCE2EC")
        mid_ty = curr_y + total_row_h // 2
        draw.text((col_x[0] + col_widths[0] // 2, mid_ty), "Total", fill="#5D223E", font=f_cell_b, anchor="mm")
        pad_r = 22
        draw.text((col_x[2] + col_widths[2] - pad_r, mid_ty), fmt_rp(c["total_asli"]), fill="#5D223E", font=f_cell_b, anchor="rm")
        draw.text((col_x[3] + col_widths[3] - pad_r, mid_ty), fmt_rp(c["total_diskon"], neg=True), fill="#5D223E", font=f_cell_b, anchor="rm")
        draw.text((col_x[4] + col_widths[4] - pad_r, mid_ty), fmt_rp(c["total_ongkir_net"]), fill="#5D223E", font=f_cell_b, anchor="rm")
        draw.text((col_x[5] + col_widths[5] - pad_r, mid_ty), fmt_rp(c["grand_total"]), fill="#8B1248", font=f_cell_b, anchor="rm")

        draw.rectangle([margin_x, table_top, margin_x + table_w, curr_y + total_row_h], outline="#D97AA4", width=2)
        for i in range(1, len(col_widths)):
            draw.line([col_x[i], curr_y, col_x[i], curr_y + total_row_h], fill="#F1C7D9", width=1)

        y = curr_y + total_row_h + gap_between_bills

    # Tabel Merge (Hanya Total Harga per orang jika ada lebih dari 1 bill)
    if show_merge:
        draw.text((margin_x, y), "RINGKASAN TOTAL GABUNGAN", fill="#8B1248", font=f_title)
        m_top = y + 52
        curr_y = m_top

        m_widths = [500, 416, 416]
        m_x = [margin_x, margin_x + m_widths[0], margin_x + m_widths[0] + m_widths[1]]

        draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + table_head_h], fill="#A3165B")
        m_headers = ["Nama", "Total Harga", "Total Talangin"]
        for i, h_text in enumerate(m_headers):
            cx = m_x[i] + m_widths[i] // 2
            cy = curr_y + table_head_h // 2
            draw.text((cx, cy), h_text, fill="#FFFFFF", font=f_head, anchor="mm")
            if i > 0:
                draw.line([m_x[i], curr_y, m_x[i], curr_y + table_head_h], fill="#C94A82", width=1)

        curr_y += table_head_h
        for p_idx, p in enumerate(people):
            bg = "#FFFFFF" if p_idx % 2 == 0 else "#FFF7FA"
            draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + merge_row_h], fill=bg)
            draw.line([margin_x, curr_y + merge_row_h, margin_x + table_w, curr_y + merge_row_h], fill="#F1C7D9", width=1)
            for i in range(1, 3):
                draw.line([m_x[i], curr_y, m_x[i], curr_y + merge_row_h], fill="#F1C7D9", width=1)

            mid_y = curr_y + merge_row_h // 2
            draw.text((m_x[0] + 28, mid_y), p, fill="#5D223E", font=f_cell_b, anchor="lm")
            draw.text((m_x[1] + m_widths[1] - 28, mid_y), fmt_rp(total_per_orang[p]), fill="#8B1248", font=f_cell_b, anchor="rm")
            draw.text((m_x[2] + m_widths[2] - 28, mid_y), fmt_rp(talangin_per_orang[p]), fill="#3D2230", font=f_cell, anchor="rm")
            curr_y += merge_row_h

        draw.rectangle([margin_x, curr_y, margin_x + table_w, curr_y + total_row_h], fill="#FCE2EC")
        mid_ty = curr_y + total_row_h // 2
        draw.text((m_x[0] + 28, mid_ty), "Total Keseluruhan", fill="#5D223E", font=f_cell_b, anchor="lm")
        draw.text((m_x[1] + m_widths[1] - 28, mid_ty), fmt_rp(grand_total_all), fill="#8B1248", font=f_cell_b, anchor="rm")
        draw.text((m_x[2] + m_widths[2] - 28, mid_ty), fmt_rp(grand_total_all), fill="#5D223E", font=f_cell_b, anchor="rm")

        draw.rectangle([margin_x, m_top, margin_x + table_w, curr_y + total_row_h], outline="#D97AA4", width=2)
        for i in range(1, 3):
            draw.line([m_x[i], curr_y, m_x[i], curr_y + total_row_h], fill="#F1C7D9", width=1)

        y = curr_y + total_row_h + 30

    # Kotak Rincian Transfer (tanpa biaya netto)
    draw.rectangle([margin_x, y, margin_x + table_w, y + footer_h], fill="#FDF3F7", outline="#E8B2C8", width=2)
    draw.text((margin_x + 26, y + 22), "RINCIAN TRANSFER", fill="#8B1248", font=f_box_t)

    ty = y + 58
    if not transfers:
        draw.text((margin_x + 26, ty), "Belum ada rincian", fill="#8B1248", font=f_box_val)
    else:
        for d_name, c_name, amt in transfers:
            draw.text((margin_x + 26, ty), f"{d_name} → {c_name}: {fmt_rp(amt)}", fill="#8B1248", font=f_box_val)
            ty += 34

    # Watermark pink di pojok kiri bawah PNG
    draw.text(
        (margin_x, total_height - 26),
        "",
        fill="#E07AA8",
        font=f_wm,
        anchor="lm",
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


# --- START APP ---
st.title("🎀 Kalkulator Split Bill 🎀")

if "bills" not in st.session_state:
    st.session_state["bills"] = [make_empty_bill()]

# Input Orang
st.subheader("Siapa Aja?")
people_input = st.text_input(
    "Nama (pisahkan dengan koma)",
    value="",
    placeholder="Contoh: JEL, ANGEL, GEL",
)
people = [p.strip() for p in people_input.split(",") if p.strip()]

col_b1, col_b2 = st.columns([1, 1])
if col_b1.button("Tambah Bill"):
    st.session_state["bills"].append(make_empty_bill())
    st.rerun()

if len(st.session_state["bills"]) > 1:
    if col_b2.button("Hapus Bill Terakhir"):
        st.session_state["bills"].pop()
        st.rerun()

bills = st.session_state["bills"]
tabs = st.tabs([b["title"] or f"Bill {i + 1}" for i, b in enumerate(bills)])

bills_calc = []

for b_idx, (tab, data) in enumerate(zip(tabs, bills)):
    with tab:
        default_payer_idx = people.index(data["payer"]) if data["payer"] in people else 0
        data["payer"] = st.selectbox(
            "Siapa yang talangin?",
            people,
            index=default_payer_idx,
            key=f"b_{b_idx}_payer",
        ) if people else ""

        # Scan Struk dengan OCR (Tanpa AI / Tanpa API Key)
        st.subheader("Scan Struk (Bisa Manual, Skip Bagian Ini)")
        input_mode = st.radio(
            "Pilih metode (pastikan foto jelas dan tidak miring):",
            ["Upload Foto", "Kamera"],
            horizontal=True,
            key=f"b_{b_idx}_mode",
        )

        image = None
        if input_mode == "Upload Foto":
            uploaded_file = st.file_uploader(
                "Upload struk (JPG/PNG)",
                type=["jpg", "jpeg", "png"],
                key=f"b_{b_idx}_upload",
            )
            if uploaded_file:
                image = Image.open(uploaded_file)
        else:
            camera_file = st.camera_input("Foto struk", key=f"b_{b_idx}_cam")
            if camera_file:
                image = Image.open(camera_file)

        if image:
            st.image(image, use_container_width=True)
            if st.button("Baca Struk", key=f"b_{b_idx}_scan"):
                with st.spinner("Sedang membaca teks struk..."):
                    try:
                        parsed = baca_struk_ocr(image, people)
                        data["items"] = parsed["items"]
                        data["ongkir"] = parsed["ongkir"]
                        data["biaya_lain"] = parsed["biaya_lain"]
                        data["diskon_makanan"] = parsed["diskon_makanan"]
                        data["diskon_ongkir"] = parsed["diskon_ongkir"]
                        data["raw_ocr_text"] = parsed["raw_ocr_text"]
                        if parsed["items"]:
                            st.success(f"Berhasil membaca {len(parsed['items'])} item! Cek dan sesuaikan di bawah ya.")
                        else:
                            st.warning("Belum ada item harga yang terdeteksi otomatis. Cek teks mentah di bawah atau tambah item manual.")
                    except Exception as e:
                        st.error(f"Gagal membaca struk: {e}")

        if data.get("raw_ocr_text"):
            with st.expander("Lihat Teks Mentah Hasil Scan"):
                st.text(data["raw_ocr_text"])

        with st.expander("Edit Judul & Info Transaksi"):
            data["title"] = st.text_input(
                "Judul",
                value=data.get("title", ""),
                placeholder="Contoh: SPLIT BILL NASI GALUNG AHAN",
                key=f"b_{b_idx}_title",
            )
            data["subtitle"] = st.text_input(
                "Subjudul",
                value=data.get("subtitle", ""),
                placeholder="Contoh: RABU, 1 JAN 2027",
                key=f"b_{b_idx}_sub",
            )

        # Pilih Menu Punya Siapa
        st.subheader("Pilih Menu Ini Punya Siapa")

        with st.expander("Tambah Item Manual"):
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
            if st.button("Tambah Item", key=f"b_{b_idx}_add_item"):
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
                key=f"b_{b_idx}_name_{i}",
                label_visibility="collapsed",
            )
            item["name"] = edited_name

            edited_price = col2.number_input(
                "Harga",
                min_value=0,
                value=int(item["price"]),
                step=1000,
                key=f"b_{b_idx}_price_{i}",
                label_visibility="collapsed",
            )
            item["price"] = float(edited_price)

            default_own = [o for o in item.get("owners", []) if o in people]
            selected = col3.multiselect(
                "Punya siapa?",
                people,
                default=default_own,
                key=f"b_{b_idx}_owner_{i}",
                label_visibility="collapsed",
            )
            item["owners"] = selected

            if col4.button("🗑️", key=f"b_{b_idx}_del_{i}"):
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

        # Pengaturan Diskon Makanan & Ongkir
        st.subheader("Diskon, Ongkir & Biaya Lain")

        st.markdown("**Diskon Makanan (hanya memotong harga makanan)**")
        data["tipe_diskon"] = st.radio(
            "Jenis diskon makanan:",
            ["Persen dengan Maksimal (%)", "Nominal Tetap (Rp)"],
            horizontal=True,
            key=f"b_{b_idx}_tipe_diskon",
        )
        if data["tipe_diskon"] == "Nominal Tetap (Rp)":
            total_diskon = st.number_input(
                "Total Diskon Makanan (Rp)",
                min_value=0,
                value=int(data.get("diskon_makanan", 0)),
                step=1000,
                key=f"b_{b_idx}_dm",
            )
            data["diskon_makanan"] = total_diskon
        else:
            cd1, cd2 = st.columns(2)
            persen_diskon = cd1.number_input(
                "Persentase Diskon (%)",
                min_value=0,
                max_value=100,
                value=int(data.get("persen_diskon", 0)),
                key=f"b_{b_idx}_pd",
            )
            maks_diskon = cd2.number_input(
                "Maksimal Potongan (Rp, 0 = tanpa batas)",
                min_value=0,
                value=int(data.get("maks_diskon", 0)),
                step=1000,
                key=f"b_{b_idx}_md",
            )
            data["persen_diskon"] = persen_diskon
            data["maks_diskon"] = maks_diskon
            hitung_persen = total_asli * (persen_diskon / 100)
            total_diskon = min(hitung_persen, maks_diskon) if maks_diskon > 0 else hitung_persen
            st.caption(f"Diskon makanan terpakai: **{fmt_rp(total_diskon)}**")

        st.markdown("**Ongkir, Diskon Ongkir & Pajak/Biaya Lain**")
        co1, co2, co3 = st.columns(3)
        data["ongkir"] = co1.number_input(
            "Ongkir Asli (Rp)",
            min_value=0,
            value=int(data.get("ongkir", 0)),
            step=1000,
            key=f"b_{b_idx}_ongkir",
        )
        data["diskon_ongkir"] = co2.number_input(
            "Diskon Ongkir (Rp)",
            min_value=0,
            value=int(data.get("diskon_ongkir", 0)),
            step=1000,
            key=f"b_{b_idx}_dongkir",
        )
        data["biaya_lain"] = co3.number_input(
            "Pajak / Biaya Lain (Rp)",
            min_value=0,
            value=int(data.get("biaya_lain", 0)),
            step=1000,
            key=f"b_{b_idx}_biaya_lain",
        )

        ongkir_bersih = max(data["ongkir"] - data["diskon_ongkir"], 0)
        total_ongkir_net = ongkir_bersih + data["biaya_lain"]
        ongkir_per_orang = total_ongkir_net / len(people) if len(people) > 0 else 0

        st.caption(
            f"Ongkir Bersih = {fmt_rp(data['ongkir'])} - {fmt_rp(data['diskon_ongkir'])} = **{fmt_rp(ongkir_bersih)}** | "
            f"Total Ongkir & Pajak = {fmt_rp(ongkir_bersih)} + {fmt_rp(data['biaya_lain'])} = **{fmt_rp(total_ongkir_net)}** "
            f"(dibagi rata **{fmt_rp(ongkir_per_orang)} / orang**)"
        )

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
                "ongkir": ongkir_per_orang,
                "total": tot,
            })

        total_subtotal = max(total_asli - total_diskon, 0)
        grand_total = total_subtotal + total_ongkir_net

        bills_calc.append({
            "rows": rows,
            "total_asli": total_asli,
            "total_diskon": total_diskon,
            "total_ongkir_net": total_ongkir_net,
            "grand_total": grand_total,
        })

# Generate & Download PNG Gabungan Semua Bill
st.divider()
st.subheader("Hasil")

if not people:
    st.info("Isi dulu semuanya.")
else:
    png_buffer = create_combined_png(bills, bills_calc, people)
    st.image(png_buffer, caption="Preview Ringkasan Split Bill", use_container_width=True)
    st.download_button(
        label="Download Ringkasan (PNG)",
        data=png_buffer,
        file_name="ringkasan-split-bill.png",
        mime="image/png",
    )
