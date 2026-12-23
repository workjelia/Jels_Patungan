import io
import json
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import google.generativeai as genai

st.set_page_config(page_title="Split Bill AI", page_icon="🎀", layout="centered")

# Custom CSS serba pink
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #FFF5F8 0%, #FFE6F0 100%);
    }
    h1, h2, h3 {
        color: #C2185B !important;
    }
    .stButton > button {
        background-color: #FF4D8D;
        color: white;
        border: none;
        border-radius: 12px;
        font-weight: 600;
    }
    .stButton > button:hover {
        background-color: #E03574;
        color: white;
    }
    .stDownloadButton > button {
        background-color: #D81B60;
        color: white;
        border: none;
        border-radius: 12px;
        font-weight: 600;
        width: 100%;
        padding: 0.6rem 1rem;
    }
    .stDownloadButton > button:hover {
        background-color: #AD1457;
        color: white;
    }
    div[data-testid="stExpander"] {
        background-color: #FFF0F5;
        border: 1px solid #F8BBD0;
        border-radius: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def create_summary_png(rows, subtotal, tax, service, discount, grand_total):
    """Generate gambar PNG ringkasan split bill bernuansa pink."""
    width = 900
    row_height = 54
    header_height = 150
    footer_height = 130
    height = header_height + (len(rows) * row_height) + footer_height

    img = Image.new("RGB", (width, height), "#FFF0F5")
    draw = ImageDraw.Draw(img)

    # Load font default (atau DejaVuSans jika tersedia di server Linux Streamlit Cloud)
    def get_font(size, bold=False):
        paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in paths:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    f_title = get_font(34, bold=True)
    f_sub = get_font(20, bold=False)
    f_bold = get_font(22, bold=True)
    f_text = get_font(20, bold=False)

    # Header card
    draw.rounded_rectangle([30, 25, width - 30, 125], radius=22, fill="#FF4D8D")
    draw.text((60, 48), "Ringkasan Split Bill", fill="#FFFFFF", font=f_title)
    draw.text(
        (60, 92),
        f"Subtotal: Rp {subtotal:,.0f}  |  Pajak+Service: Rp {tax + service:,.0f}  |  Diskon: -Rp {discount:,.0f}",
        fill="#FFE6F0",
        font=f_sub,
    )

    # Daftar orang
    y = header_height
    for i, r in enumerate(rows):
        bg = "#FFFFFF" if i % 2 == 0 else "#FFE4EE"
        draw.rounded_rectangle(
            [30, y, width - 30, y + row_height - 8],
            radius=12,
            fill=bg,
            outline="#F8BBD0",
            width=2,
        )
        draw.text((55, y + 11), r["nama"], fill="#4A152C", font=f_bold)
        draw.text(
            (width - 55, y + 11),
            f"Rp {r['total']:,.0f}",
            fill="#C2185B",
            font=f_bold,
            anchor="ra",
        )
        y += row_height

    # Footer Grand Total
    draw.rounded_rectangle(
        [30, y + 20, width - 30, y + 100],
        radius=18,
        fill="#FCE4EC",
        outline="#FF4D8D",
        width=3,
    )
    draw.text((55, y + 46), "Grand Total", fill="#880E4F", font=f_title)
    draw.text(
        (width - 55, y + 46),
        f"Rp {max(grand_total, 0):,.0f}",
        fill="#C2185B",
        font=f_title,
        anchor="ra",
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


st.title("🎀 Split Bill AI")

# Ambil API key dari Secrets Streamlit Cloud atau input manual di sidebar
api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
if not api_key:
    api_key = st.sidebar.text_input("Gemini API Key", type="password")

if api_key:
    genai.configure(api_key=api_key)

if "bill_data" not in st.session_state:
    st.session_state["bill_data"] = {
        "items": [],
        "tax": 0,
        "service_charge": 0,
        "discount": 0,
    }

# 1. Input orang
st.subheader("1. Siapa Saja yang Ikut?")
people_input = st.text_input("Nama (pisahkan dengan koma)", value="Aku, Budi, Citra")
people = [p.strip() for p in people_input.split(",") if p.strip()]
if not people:
    st.warning("Masukkan minimal 1 nama dulu ya.")
    st.stop()

# 2. Scan Struk
st.subheader("2. Scan Struk dengan AI")
input_mode = st.radio(
    "Pilih metode:",
    ["Upload Foto", "Kamera", "Contoh Struk"],
    horizontal=True,
)

image = None
if input_mode == "Upload Foto":
    uploaded_file = st.file_uploader("Upload struk (JPG/PNG)", type=["jpg", "jpeg", "png"])
    if uploaded_file:
        image = Image.open(uploaded_file)
elif input_mode == "Kamera":
    camera_file = st.camera_input("Foto struk")
    if camera_file:
        image = Image.open(camera_file)
else:
    if st.button("Muat Contoh Struk"):
        st.session_state["bill_data"] = {
            "items": [
                {"name": "Nasi Goreng Spesial", "qty": 1, "price": 35000},
                {"name": "Mie Ayam Jamur", "qty": 1, "price": 30000},
                {"name": "Es Teh Manis", "qty": 3, "price": 24000},
                {"name": "Kentang Goreng", "qty": 1, "price": 25000},
            ],
            "tax": 11400,
            "service_charge": 5700,
            "discount": 0,
        }
        st.success("Contoh struk dimuat!")

if image:
    st.image(image, use_container_width=True)
    if st.button("Baca Struk dengan AI"):
        if not api_key:
            st.error("Masukkan Gemini API Key di sidebar dulu ya.")
        else:
            with st.spinner("Membaca struk..."):
                try:
                    model = genai.GenerativeModel("gemini-1.5-flash")
                    prompt = """
                    Baca struk ini dan keluarkan HANYA JSON valid tanpa markdown:
                    {
                      "items": [{"name": "Nama Item", "qty": 1, "price": 25000}],
                      "tax": 0,
                      "service_charge": 0,
                      "discount": 0
                    }
                    Catatan: price adalah total harga (qty * harga satuan) dalam integer.
                    """
                    response = model.generate_content([prompt, image])
                    raw_text = (
                        response.text.strip()
                        .removeprefix("```json")
                        .removeprefix("```")
                        .removesuffix("```")
                        .strip()
                    )
                    st.session_state["bill_data"] = json.loads(raw_text)
                    st.success("Struk berhasil dibaca!")
                except Exception as e:
                    st.error(f"Gagal membaca struk: {e}")

# 3. Daftar Item
data = st.session_state["bill_data"]
st.subheader("3. Daftar Item & Pembagian")

with st.expander("➕ Tambah Item Manual"):
    c1, c2, c3 = st.columns([3, 1, 2])
    new_name = c1.text_input("Nama item", key="new_name")
    new_qty = c2.number_input("Qty", min_value=1, value=1, key="new_qty")
    new_price = c3.number_input("Total (Rp)", min_value=0, step=1000, key="new_price")
    if st.button("Tambah Item"):
        if new_name and new_price > 0:
            data["items"].append({"name": new_name, "qty": int(new_qty), "price": float(new_price)})
            st.rerun()

totals = {p: 0.0 for p in people}
items_to_delete = []

for i, item in enumerate(data["items"]):
    col1, col2, col3, col4 = st.columns([3, 2, 3, 1])
    col1.write(f"**{item['name']}** (x{item['qty']})")
    col2.write(f"Rp {item['price']:,.0f}")
    selected = col3.multiselect(
        "Siapa?",
        people,
        default=people,
        key=f"item_{i}",
        label_visibility="collapsed",
    )
    if col4.button("🗑️", key=f"del_{i}"):
        items_to_delete.append(i)

    if selected:
        share = item["price"] / len(selected)
        for p in selected:
            totals[p] += share

if items_to_delete:
    for idx in sorted(items_to_delete, reverse=True):
        data["items"].pop(idx)
    st.rerun()

subtotal = sum(totals.values())

# 4. Pajak, Service, Diskon
st.subheader("4. Pajak, Service & Diskon")
ct1, ct2 = st.columns(2)
tax = ct1.number_input("Pajak / PB1 (Rp)", min_value=0, value=int(data.get("tax", 0)), step=1000)
service = ct2.number_input("Service (Rp)", min_value=0, value=int(data.get("service_charge", 0)), step=1000)

tipe_diskon = st.radio(
    "Jenis Diskon:",
    ["Nominal Tetap (Rp)", "Persen dengan Maksimal (%)"],
    horizontal=True,
)

if tipe_diskon == "Nominal Tetap (Rp)":
    discount = st.number_input("Total Diskon (Rp)", min_value=0, value=int(data.get("discount", 0)), step=1000)
else:
    cd1, cd2 = st.columns(2)
    persen_diskon = cd1.number_input("Persentase (%)", min_value=0, max_value=100, value=50)
    maks_diskon = cd2.number_input("Maksimal (Rp)", min_value=0, value=30000, step=1000)
    hitung_persen = subtotal * (persen_diskon / 100)
    discount = min(hitung_persen, maks_diskon) if maks_diskon > 0 else hitung_persen

metode_diskon = st.radio(
    "Cara bagi diskon:",
    ["Proporsional", "Bagi rata per orang"],
    horizontal=True,
)

# 5. Output Ringkasan PNG saja
st.subheader("5. Download Ringkasan (PNG)")
grand_total = subtotal + tax + service - discount

rows = []
for p, base_amount in totals.items():
    if subtotal > 0:
        porsi_pajak_service = (base_amount / subtotal) * (tax + service)
        if metode_diskon == "Proporsional":
            porsi_diskon = (base_amount / subtotal) * discount
        else:
            porsi_diskon = discount / len(people)
        final_amount = max(base_amount + porsi_pajak_service - porsi_diskon, 0)
    else:
        final_amount = 0
    rows.append({"nama": p, "total": final_amount})

png_buffer = create_summary_png(rows, subtotal, tax, service, discount, grand_total)

st.image(png_buffer, caption="Preview Ringkasan Split Bill", use_container_width=True)
st.download_button(
    label="⬇️ Download Ringkasan (PNG)",
    data=png_buffer,
    file_name="ringkasan-split-bill.png",
    mime="image/png",
)