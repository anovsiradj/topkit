---
name: tkinter-unicode-icons
description: >
  Escape unicode di string Python untuk ikon Tkinter: karakter supplementary
  plane (emoji, > U+FFFF) WAJIB memakai escape 8 digit \U0001F4C1, karena \u1F4C1
  akan diparsing sebagai U+1F4C + karakter literal "1" dan tampil sebagai
  karakter rusak. Use saat menampilkan emoji/ikon di Label/Button Tkinter.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6). Semua platform.
metadata:
  source: prodex (apps/prodex/app/ui/theme.py, ICONS dict)
  version: "1.0"
---

# tkinter-unicode-icons

## Kapan dipakai
Saat ikon/emoji pada `ttk.Label`/`ttk.Button` tampil sebagai karakter aneh
(mojibake) atau dua karakter terpisah.

## Aturan escape

| Jenis | Escape | Contoh |
| --- | --- | --- |
| BMP (U+0000–U+FFFF) | `\uXXXX` (4 digit) | `"\u25B6"` = ▶ |
| Supplementary plane (> U+FFFF, emoji) | `\UXXXXXXXX` (8 digit) | `"\U0001F4C1"` = 📁 |

```python
# SALAH — "\u1F4C1" dibaca Python sebagai U+1F4C + "1" -> karakter rusak + "1"
icon = "\u1F4C1"

# BENAR — escape 8 digit
icon = "\U0001F4C1"     # 📁 folder
```

## Pola ICONS dict (ikon bernama, hindari escape inline yang membingungkan)

```python
ICONS = {
    # Navigasi (BMP, 4 digit cukup)
    "chevron_right": "\u25B6",
    "chevron_down":  "\u25BC",
    # Aksi (supplementary plane, WAJIB 8 digit)
    "delete": "\U0001F5D1",     # 🗑
    "search": "\U0001F50D",     # 🔍
    "folder": "\U0001F4C1",     # 📁
}

def get_icon(name: str) -> str:
    return ICONS.get(name, "")
```

## Quirk & edge case
- Semua karakter di luar BMP (emoji, banyak simbol) butuh `\U` 8 digit; `\u`
  hanya 4 digit dan akan "memakan" 4 hex pertama lalu menyisakan sisanya
  sebagai karakter literal.
- Lebih aman simpan ikon di dict bernama (seperti di atas) daripada inline,
  supaya yang membaca kode tidak salah baca jumlah digit.
- Beberapa font sistem tidak memiliki glyph emoji — kalau ikon kosong, itu
  masalah font, bukan escape.
