---
name: tkinter-ttk-quirks
description: >
  Quirk ttk vs tk di Tkinter: ttk widget BUKAN subclass tk.Frame/tk.Widget
  (isinstance gagal, pakai winfo_class()), jangan set background ttk ke
  "transparent" (clam akan collapse tombol jadi beberapa piksel), selalu
  theme_use("clam") untuk style kustom, dan pola style.configure/style.map.
  Use saat menguji tipe widget, membuat ghost button, atau meng-custom theme.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6), tema clam (Linux/Windows/macOS).
metadata:
  source: prodex (apps/prodex/app/ui/theme.py)
  version: "1.0"
---

# tkinter-ttk-quirks

## Kapan dipakai
Saat kamu mendapati `isinstance(widget, tk.Frame)` mengembalikan `False` untuk
widget ttk, saat tombol tiba-tiba kolaps jadi beberapa piksel, atau saat
mengubah warna/style ttk tidak berpengaruh.

## 1. ttk widget bukan subclass tk.Widget

`ttk.Frame`, `ttk.Label`, `ttk.Button` **bukan** `tk.Frame`/`tk.Widget` subclass
pada implementasi ini, sehingga:

```python
isinstance(ttk_widget, tk.Frame)   # False  <- jebakan, test jadi vacuous pass
```

Untuk memfilter widget, pakai `winfo_class()` atau kelas ttk itu sendiri:

```python
if widget.winfo_class() == "TFrame": ...
# atau
isinstance(widget, ttk.Frame)
```

## 2. Jangan pernah set background ttk ke "transparent"

Tk tidak punya warna bernama `"transparent"`. Pada tema `clam`, elemen
`Button.border` tidak bisa membangun border 3D-nya dan tidak menyumbang ukuran,
sehingga **tombol kolaps menjadi beberapa piksel dan praktis tidak bisa
diklik**. Solusinya: pakai warna background asli dari surface tempat tombol
berada (ghost button):

```python
# SALAH
style.configure("Ghost.TButton", background="transparent")

# BENAR
style.configure("Ghost.TButton",
    background=colors["bg_primary"],      # warna surface, bukan "transparent"
    foreground=colors["text_primary"],
    borderwidth=0, padding=(4, 2))
style.map("Ghost.TButton",
    background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])],
    foreground=[("disabled", colors["text_muted"])])
```

## 3. Selalu `theme_use("clam")` untuk style kustom

Tema default (mis. `default`/`alt`) mengabaikan banyak properti style. Untuk
kustomisasi warna yang bisa diandalkan:

```python
style = ttk.Style(root)
style.theme_use("clam")     # paling bisa di-custom
```

## 4. Pola style kustom

```python
style.configure("Card.TFrame", background=colors["bg_secondary"], relief="flat")
style.configure("CardTitle.TLabel", background=colors["bg_secondary"],
                foreground=colors["text_primary"], font=(family, 13, "bold"))
style.map("Card.TFrame", background=[("active", colors["bg_hover"])])
# turunkan style: style "CardHover.TFrame" otomatis mewarisi "Card.TFrame"
```

## Quirk & edge case
- `widget.configure(bg=...)` pada `tk.Canvas`/`tk.Frame` (bukan ttk) memang
  jalan; masalah "transparent" itu spesifik ttk + clam.
- `winfo_class()` mengembalikan nama kelas Tcl: `"Canvas"`, `"TFrame"`,
  `"TLabel"`, `"TButton"`, `"Frame"`, `"Label"`, dst.
- Style name bertitik (`Card.TFrame`) bersifat hierarkis: `CardHover.TFrame`
  mewarisi `Card.TFrame` kecuali di-override — berguna untuk state hover/selected.
