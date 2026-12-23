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
    persen_diskon = cd1.number_input("Persentase Diskon (%)", min_value=0, max_value=100, value=50)
    maks_diskon = cd2.number_input("Maksimal Potongan (Rp, 0 = tanpa batas)", min_value=0, value=40000, step=1000)
    hitung_persen = total_asli * (persen_diskon / 100)
    total_diskon = min(hitung_persen, maks_diskon) if maks_diskon > 0 else hitung_persen
    diskon_label = f"Diskon ({persen_diskon}%)"
    st.caption(f"Diskon makanan terpakai: **{fmt_rp(total_diskon)}**")

st.markdown("**2) Ongkir, Diskon Ongkir & Pajak/Biaya Lain**")
co1, co2, co3 = st.columns(3)
ongkir_raw = co1.number_input("Ongkir Asli (Rp)", min_value=0, value=int(data.get("ongkir", 0)), step=1000)
diskon_ongkir = co2.number_input("Diskon Ongkir (Rp)", min_value=0, value=int(data.get("diskon_ongkir", 0)), step=1000)
biaya_lain = co3.number_input("Pajak / Biaya Lain (Rp)", min_value=0, value=int(data.get("biaya_lain", 0)), step=1000)

# Diskon ongkir HANYA memotong ongkir_raw (tidak menyentuh pajak/biaya lain)
ongkir_bersih = max(ongkir_raw - diskon_ongkir, 0)
total_ongkir_net = ongkir_bersih + biaya_lain
ongkir_per_orang = total_ongkir_net / len(people) if len(people) > 0 else 0

st.caption(
    f"Ongkir Bersih = {fmt_rp(ongkir_raw)} - {fmt_rp(diskon_ongkir)} = **{fmt_rp(ongkir_bersih)}** | "
    f"Total Ongkir & Pajak = {fmt_rp(ongkir_bersih)} + {fmt_rp(biaya_lain)} = **{fmt_rp(total_ongkir_net)}** "
    f"(dibagi rata **{fmt_rp(ongkir_per_orang)} / orang**)"
)

# 5. Generate & Download PNG
st.subheader("5. Download Ringkasan (PNG)")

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
    title=data.get("title", "RINGKASAN SPLIT BILL"),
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
