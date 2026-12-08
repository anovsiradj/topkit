---
name: tkinter-layout-grid
description: >
  Layout grid/pack/place di Tkinter: pola grid dengan kolom sama lebar,
  aspect-ratio cell (mis. 3:4) tanpa CSS, pack_propagate(False), sticky="new",
  place() vs pack() untuk ukuran eksak, dan FlowFrame untuk badge yang wrap.
  Use saat membuat grid card yang harus menjaga rasio tetap, atau saat child
  "mengalahkan" tinggi yang sudah di-set.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6). Semua platform.
metadata:
  source: prodex (apps/prodex/app/ui/mainbar.py, components.py)
  version: "1.0"
---

# tkinter-layout-grid

## Kapan dipakai
Saat kamu membuat grid kartu (Bootstrap `.row.row-cols-N`) di Tk, atau saat
sebuah cell/frame harus dipaksa memiliki rasio tetap (height:width = 3:4),
atau saat konten child membuat frame membesar melebihi tinggi yang ditetapkan.

## Tk tidak punya "aspect-ratio box"
Tidak ada properti CSS-like `aspect-ratio`. Solusinya: tinggi cell dihitung
ulang dari lebar yang dialokasikan pada setiap `<Configure>`.

```python
GRID_ASPECT_RATIO = 3 / 4          # height = width * 0.75

def keep_aspect_ratio(container: tk.Widget, ratio: float):
    # pack_propagate(False) WAJIB: tanpa ini, request tinggi dari child
    # menang atas tinggi yang kita set, cell jadi setinggi kontennya.
    container.pack_propagate(False)

    def apply(event=None):
        width = event.width if event else container.winfo_width()
        if width <= 1:
            return
        height = int(round(width * ratio))
        if container.winfo_height() != height:
            container.configure(height=height)

    container.bind("<Configure>", apply)
    return apply
```

## Grid: kolom sama lebar, termasuk baris terakhir yang tidak penuh

```python
cols = 4
for i in range(0, len(items), cols):
    row = ttk.Frame(self.inner)
    row.pack(fill=tk.X, pady=(0, Spacing.md))
    row.grid_rowconfigure(0, weight=1)
    for j in range(cols):
        row.grid_columnconfigure(j, weight=1, uniform="gridcol")  # kolom sama lebar
        column = ttk.Frame(row)
        # sticky="new" (BUKAN "nsew"): dengan "nsew" baris akan meregangkan
        # semua cell ke yang tertinggi, sehingga cell yang lebih sempit
        # kehilangan rasionya karena rounding grid 1px.
        column.grid(column=j, row=0, sticky="new", padx=Spacing.sm)
        idx = i + j
        if idx >= len(items):
            keep_aspect_ratio(column, GRID_ASPECT_RATIO)   # cell kosong tetap menjaga kolom
            continue
        card = Card(column, items[idx], layout="column")
        # place (bukan pack) supaya card setinggi selberapa pun: pack akan
        # membiarkan konten overflow dari tinggi tetap sel.
        card.place(relx=0, rely=0, relwidth=1, relheight=1)
        keep_aspect_ratio(column, GRID_ASPECT_RATIO)
```

## place() vs pack() vs grid()
- `pack`/`grid`: ukuran frame ditentukan oleh konten (atau propagate).
- `place(relx, rely, relwidth, relheight)`: mengisi area secara eksak — untuk
  konten di dalam cell yang tingginya sudah dipatenkan.
- `pack_propagate(False)` pada container: anak tidak bisa mengubah ukuran
  container lewat geometry manager.

## FlowFrame: badge/chip yang wrap ke baris baru
Saat sidebar hanya 240px, banyak badge akan terpotong. Pakai frame yang
meletakkan child left-to-right dan wrap:

```python
class FlowFrame(ttk.Frame):
    def __init__(self, parent, gap=4, **kwargs):
        super().__init__(parent, **kwargs)
        self.gap = gap
        self._items = []
        self.pack_propagate(False)          # tinggi dikelola manual
        self.bind("<Configure>", self._relayout)

    def add(self, widget):
        self._items.append(widget)
        self._relayout()

    def _relayout(self, event=None):
        width = self.winfo_width()
        if width <= 1:
            return
        x = y = row_height = 0
        for w in self._items:
            if w.winfo_class() == "TLabel":
                w.configure(wraplength=0)    # reset dulu supaya bisa un-wrap saat melebar
                if w.winfo_reqwidth() > width:
                    w.configure(wraplength=max(1, width - 2))
            cw, ch = w.winfo_reqwidth(), w.winfo_reqheight()
            if x > 0 and x + cw > width:
                y += row_height; x = 0; row_height = 0
            w.place(x=x, y=y)
            x += cw + self.gap
            row_height = max(row_height, ch)
        self.configure(height=y + row_height)
```

## Quirk & edge case
- `sticky="nsew"` pada cell dengan tinggi tetap akan **meregangkan** cell;
  pakai `"new"` agar cell mempertahankan tinggi dari aspect ratio.
- Lebar 1px (belum ter-layout) selalu di-skip (`if width <= 1: return`) agar
  tidak loop `<Configure>`.
- `uniform="gridcol"` pada `grid_columnconfigure` adalah kunci kolom sama lebar;
  tanpa itu kolom mengikuti konten masing-masing.
- Untuk label yang bisa wrap, reset `wraplength=0` sebelum mengukur
  `winfo_reqwidth()`, jika tidak, lebar req dari wrap sebelumnya yang dipakai.
