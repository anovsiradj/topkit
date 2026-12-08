---
name: tkinter-scrolling
description: >
  Scrollable Canvas + mouse wheel di Tkinter (Linux/X11, Windows, macOS). Use
  saat membuat area konten yang bisa di-scroll dengan Canvas + Scrollbar: wheel
  event yang benar per platform (<Button-4>/<Button-5> vs <MouseWheel>), binding
  global via bind_all + hit-test pointer, sinkronasi lebar inner frame dengan
  lebar canvas, scrollregion, dan unbind yang benar saat widget di-destroy.
  Juga untuk memperbaiki "wheel tidak jalan sampai scrollbar disentuh".
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6). Linux/X11, Windows, macOS.
metadata:
  source: prodex (apps/prodex/app/ui/mainbar.py)
  version: "1.0"
---

# tkinter-scrolling

## Kapan dipakai
Saat kamu membuat panel konten yang panjang (daftar card, list) memakai
`tk.Canvas` + `ttk.Scrollbar`, dan user mengeluh mouse wheel tidak jalan, atau
wheel baru jalan setelah scrollbar disentuh.

## Pola scrollable canvas yang benar

```python
self.canvas = tk.Canvas(container, highlightthickness=0, bg=bg)
self.scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=self.canvas.yview)
self.inner = ttk.Frame(self.canvas)
self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor=tk.NW)
self.canvas.configure(yscrollcommand=self.scrollbar.set)

# inner HARUS mengikuti lebar canvas, jika tidak, card collapse ke lebar natural
self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._window_id, width=e.width))
# scrollregion di-update setiap konten berubah ukuran
self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
```

Tanpa `itemconfigure(window, width=...)`, inner frame tetap selebar kontennya,
sehingga semua card menyusut dan grid/list terlihat sama.

## Wheel event: beda per platform

- **Windows/macOS**: `<MouseWheel>`, `event.delta` kelipatan 120 (positif = up).
- **Linux/X11**: `<Button-4>` (up) dan `<Button-5>` (down), `event.num` = 4/5,
  tidak ada `delta`. `<MouseWheel>` saja TIDAK cukup di Linux.

Binding ketiganya dengan `bind_all` (sekali saat build):

```python
self.canvas.bind_all("<MouseWheel>", self._on_scroll)
self.canvas.bind_all("<Button-4>", self._on_scroll)
self.canvas.bind_all("<Button-5>", self._on_scroll)
```

Handler yang menangani kedua jenis event:

```python
def _on_scroll(self, event):
    if not self._over_mainbar(event):
        return
    if getattr(event, "delta", 0):
        amount = int(-1 * (event.delta / 120))      # MouseWheel (Win/macOS)
    elif getattr(event, "num", None) in (4, 5):
        amount = -1 if event.num == 4 else 1         # Button-4/5 (Linux)
    else:
        return
    self.canvas.yview_scroll(amount, "units")
```

## Kenapa jangan andalkan `<Enter>` pada canvas
Pointer yang berada di atas **child widget** (card) membuat canvas tidak pernah
menerima `<Enter>`, sehingga binding wheel yang dipasang di `<Enter>` tidak
pernah aktif sampai scrollbar disentuh. Solusinya: binding permanen via
`bind_all` + hit-test di handler.

## Hit-test pointer: `_over_mainbar`

```python
def _over_mainbar(self, event) -> bool:
    x_root = getattr(event, "x_root", None)
    y_root = getattr(event, "y_root", None)
    if not x_root or not y_root:
        # event sintetik sering tidak membawa koordinat -> fallback ke pointer asli
        x_root, y_root = self.canvas.winfo_pointerxy()
    node = self.canvas.winfo_containing(x_root, y_root)
    while node is not None:
        if node in (self.canvas, self.scrollbar, self.inner, self.list_container):
            return True
        node = getattr(node, "master", None)
    return False
```

Ini membuat wheel hanya jalan saat pointer di area mainbar; sidebar/dialog
diabaikan.

## Unbind yang benar
`unbind_all()` **tidak menerima funcid** — dia menghapus seluruh binding
sequence pada tag `all`. Panggil saat canvas di-destroy (mis. `<Destroy>`),
kalau tidak, binding globalnya terus menahan referensi ke mainbar yang sudah
mati:

```python
self.canvas.bind("<Destroy>", self._on_canvas_destroy)

def _on_canvas_destroy(self, event):
    self.canvas.unbind_all("<MouseWheel>")
    self.canvas.unbind_all("<Button-4>")
    self.canvas.unbind_all("<Button-5>")
```

## Quirk & edge case
- `event_generate("<Button-5>")` tanpa koordinat tidak membawa `x_root`/`y_root`
  → itulah gunanya fallback `winfo_pointerxy()` di atas.
- `event_generate(..., warp=True)` benar-benar memindahkan pointer X (berguna
  untuk probe dengan `xdotool`).
- Di environment headless, `winfo_containing()` bisa mengembalikan `None`
  meskipun pointer sudah di-warp — verifikasi wheel dengan input X asli
  (`xdotool mousemove` + `xdotool click 4/5`), bukan hanya event sintetik.
- `yview_scroll(n, "units")` menggeser n unit; tanda dibalik dari delta
  (delta positif = scroll up = view mengecil).
