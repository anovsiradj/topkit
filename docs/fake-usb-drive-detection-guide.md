# Panduan Deteksi & Verifikasi Flashdisk Palsu (Fake Capacity Drive)

> **Catatan:** Dokumentasi ini berdasarkan kasus nyata: flashdisk "4TB" merek tidak dikenal (idVendor=048d, idProduct=1234) yang terbukti **kapasitas asli 0 Byte**.

---

## 1. Gejala Umum Flashdisk Palsu

| Gejala | Penjelasan |
|--------|------------|
| Kapasitas terlalu besar untuk harganya | 4TB flashdisk dijual < Rp500rb — NAND 4TB asli harga > Rp3jt |
| Device name generik | `Product: SSD`, `Manufacturer: SSD` (bukan brand asli) |
| Vendor/Product ID mencurigakan | `idVendor=048d`, `idProduct=1234` (ID placeholder/generic) |
| Error `Logical block address out of range` di dmesg | OS mencoba baca di atas kapasitas fisik asli |
| `Buffer I/O error` berulang | Gagal baca/kembalikan data yang ditulis |

---

## 2. Alat Deteksi Standar

### f3 (Fight Flash Fraud) — **Rekomendasi Utama**
```bash
# Install
sudo apt update && sudo apt install -y f3

# Tes tulis penuh (HAPUS SEMUA DATA)
sudo f3write /mnt/mountpoint

# Tes baca verifikasi
sudo f3read /mnt/mountpoint
```

### f3probe — **Quick Probe Tanpa Mount** (Destruktif)
```bash
# Tes cepat langsung ke device (HAPUS SEMUA DATA)
sudo f3probe --destructive --time-ops /dev/sdX
```

**Output palsu positif:**
```
Usable size: 0.00 Byte (0 blocks)
Announced size: 3.81 TB
Write: 512 blocks written, 0 blocks readable
```

### badblocks — Read-Only Test (Aman)
```bash
sudo badblocks -v -s /dev/sdX
```

---

## 3. Analisis dmesg — Tanda Tangan Fake Drive

```bash
dmesg -T | tail -n 50
```

**Pola error khas:**
```
sd 0:0:0:0: [sda] tag#0 Sense Key : Illegal Request [current]
sd 0:0:0:0: [sda] tag#0 Add. Sense: Logical block address out of range
sd 0:0:0:0: [sda] tag#0 CDB: Read(10) 28 00 3d 08 ff e0 00 00 01 00
critical target error, dev sda, sector 8191999744 op 0x0:(READ)
Buffer I/O error on dev sda1, logical block 1023999712, async page read
```

**Artinya:**
- Controller melaporkan 1,024,000,000 sektor × 4096B = 4.19 TB
- Error terjadi di sektor **8191999744** ≈ batas kapasitas yang dilaporkan
- Controller **menerima write tapi gagal read** → memori fisik tidak ada/rusak

---

## 4. Interpretasi Hasil f3probe

| Field | Nilai Normal | Nilai Palsu (Kasus Ini) | Artinya |
|-------|--------------|-------------------------|---------|
| Usable size | ≈ Announced size | **0.00 Byte** | Tidak ada memori fisik yang bisa dipakai |
| Announced size | Sesuai label | 3.81 TB | Yang dilaporkan ke OS (dipalsukan) |
| Module | - | 4.00 TB (2^42) | Ukuran binary controller |
| Write blocks | = Read blocks | **512 written, 0 readable** | Data hilang saat dibaca |
| Physical block size | 512B/4KB | 4.00 KB | Ukuran blok logis controller |

---

## 5. Kenapa Tidak Bisa "Diperbaiki" Software?

```
┌─────────────────────────────────────────────────────────────┐
│  OS (Kernel)                                                │
│       │                                                     │
│       ▼ READ/WRITE                                          │
│  USB Controller (Flashdisk PCB)                             │
│       │                                                     │
│       ▼ SCSI Commands                                       │
│  Flash Controller Chip (Chipsbank/Phison/Realtek dll)       │
│       │                                                     │
│       ▼ NAND Flash Interface                                │
│  [NAND DIE 1] [NAND DIE 2] ... [NAND DIE N]  ← FISIK       │
└─────────────────────────────────────────────────────────────┘
```

**Masalah:** Controller chip diprogram firmware melaporkan 4TB ke OS, tapi:
- NAND die-nya **tidak ada** (PCB kosong)
- Atau NAND die-nya **rusak total**
- Atau NAND die-nya **kecil sekali** (8-32GB) tapi address mapping dipalsukan

**Software (kernel, f3, hdparm, fdisk, REA) hanya berkomunikasi ke controller.** Tidak bisa "menciptakan" NAND yang tidak ada.

---

## 6. REA (Reverse Engineering Analyzer) — Bukan Solusi Hardware

REA digunakan untuk:
- ✅ Analisis firmware controller **jika sudah di-dump** (butuh hardware programmer)
- ✅ Reverse engineering binary/artefak yang sudah ada
- ❌ **Tidak bisa memperbaiki hardware yang rusak/hilang**
- ❌ **Tidak bisa menciptakan kapasitas storage dari kekosongan**

Jika ingin analisis firmware controller (untuk penelitian/edukasi):
1. Lepas controller dari PCB (BGA rework — butuh hot-air station)
2. Dump firmware via SPI (CH341A, Bus Pirate, Dediprog)
3. Analisis dengan REA: `inspect_firmware_regions`, `analyze_function`, dll

---

## 7. Checklist Beli Flashdisk Aman

| Kriteria | Wajib? |
|----------|--------|
| Beli dari toko resmi / authorized distributor | ✅ Ya |
| Cek serial number di website vendor (SanDisk, Samsung, Kingston, WD, Lexar, Transcend) | ✅ Ya |
| Harga wajar (4TB ≈ Rp3-4 juta) | ✅ Ya |
| Packaging asli, hologram, garansi resmi | ✅ Ya |
| Test `f3probe` / `f3write` segera setelah beli | ✅ Ya |

**Marketplace (Shopee/Tokopedia/Bukalapak) flashdisk > 2TB hampir 100% palsu.**

---

## 8. Kesimpulan Kasus Ini

| Parameter | Hasil |
|-----------|-------|
| **Device** | Generic "SSD" USB (048d:1234) |
| **Dilaporkan** | 4.19 TB (3.81 TiB) |
| **Kapasitas Asli** | **0 Byte** |
| **Status** | **Total tidak fungsi / E-waste** |
| **Solusi** | **Minta refund / ganti / beli yang asli** |

---

## 9. Referensi & Tools

- **f3 (Fight Flash Fraud):** https://github.com/AltraMayor/f3
- **Linux USB Storage Debugging:** https://www.kernel.org/doc/html/latest/driver-api/usb/bulk-endpoints.html
- **SCSI Sense Codes:** https://www.t10.org/lists/2op.htm
- **REA Documentation:** https://github.com/morluto/rea

---

> **Disclaimer:** Dokumentasi ini untuk edukasi dan referensi. Selalu backup data penting ke multiple device. Jangan percaya kapasitas ekstrem dengan harga terlalu murah.