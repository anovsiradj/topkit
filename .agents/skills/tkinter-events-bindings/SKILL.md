---
name: tkinter-events-bindings
description: >
  Event binding di Tkinter: bind vs bind_all vs bind_class, unbind vs
  unbind_all (tanpa funcid), popup menu tk_popup yang grab-nya adalah mekanisme
  dismiss (jangan grab_release), event_generate + warp untuk testing, fallback
  x_root/y_root ke winfo_pointerxy, dan menu radio yang harus berbagi StringVar.
  Use saat membuat shortcut, context menu, atau saat event tidak terkirim.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6). Semua platform.
metadata:
  source: prodex (apps/prodex/app/ui/windows.py, mainbar.py, components.py)
  version: "1.0"
---

# tkinter-events-bindings

## Kapan dipakai
Saat membuat keyboard shortcut, context menu (popup), binding global (wheel),
atau saat event tidak terkirim ke widget yang diharapkan.

## 1. bind vs bind_all vs bind_class

| Metode | Scope | Use |
| --- | --- | --- |
| `widget.bind(seq, fn)` | satu instance widget | klik pada satu tombol |
| `widget.bind_class(class, seq, fn)` | semua widget dengan class itu | perilaku default untuk semua Entry |
| `widget.bind_all(seq, fn)` | seluruh aplikasi (tag `all`) | shortcut global, wheel global |

Untuk wheel global pada canvas, pakai `bind_all` sekali saat build — jangan
pasang/dicabut berulang pada `<Enter>`/`<Leave>`.

## 2. unbind vs unbind_all

- `widget.unbind(seq)` — melepas binding pada satu widget.
- `widget.unbind_all(seq)` — **tidak menerima funcid**; menghapus seluruh
  binding sequence itu pada tag `all` (semua widget). Panggil saat widget
  di-destroy supaya tidak ada referensi ke handler yang sudah mati:

```python
self.canvas.bind("<Destroy>", self._on_destroy)

def _on_destroy(self, event):
    self.canvas.unbind_all("<MouseWheel>")
    self.canvas.unbind_all("<Button-4>")
    self.canvas.unbind_all("<Button-5>")
```

## 3. Popup menu: grab adalah mekanisme dismiss

`menu.tk_popup(x, y)` menginstall **global grab** pada menu, dan grab itulah
yang membuat klik di mana pun menutup menu (handler `Menu <Button>` Tk unpost
hanya karena grab merutekan klik ke menu). Karena itu:

```python
# SALAH — jangan panggil grab_release setelah tk_popup
menu.tk_popup(x, y)
menu.grab_release()   # tanpa grab, klik meleset ke window di bawah, popup tidak tertutup

# BENAR
menu.tk_popup(x, y)   # cukup ini; Escape juga tetap menutup
```

## 4. event_generate untuk testing + warp

```python
btn.event_generate("<Button-1>")                       # klik sintetik
card.event_generate("<Button-5>")                      # wheel down (Linux)
card.event_generate("<MouseWheel>", delta=-120)        # wheel (Win/macOS)
card.event_generate("<MouseWheel>", delta=-120, warp=True)  # warp=True = pointer X benar-benar pindah
```

- Event sintetik sering tidak membawa `x_root`/`y_root` (nilainya 0). Kalau
  handler butuh koordinat root, fallback ke pointer aktual:

```python
def _over(self, event):
    x = getattr(event, "x_root", 0) or 0
    y = getattr(event, "y_root", 0) or 0
    if not x or not y:
        x, y = self.winfo_pointerxy()
    ...
```

- `warp=True` memindahkan pointer X sungguhan — dipakai saat verifikasi dengan
  input asli (`xdotool mousemove/click`).

## 5. Menu radio harus berbagi StringVar

`add_radiobutton` yang hanya diberi `command` tidak punya indikator pilihan.
Semua entry dalam satu grup harus memakai `StringVar` yang sama:

```python
self.view_var = tk.StringVar(value="list")
for mode in ("list", "grid"):
    menu.add_radiobutton(label=mode, variable=self.view_var, value=mode,
                         command=lambda m=mode: self.set_view(m))
```

## Quirk & edge case
- Binding pada `<Enter>`/`<Leave>` widget induk **tidak terpanggil** saat
  pointer berada di atas child widget — ini akar masalah "wheel mati di atas
  card". Pakai `bind_all` + hit-test (lihat skill `tkinter-scrolling`).
- `event_generate` mengirim event ke widget itu saja; untuk event global
  pakai `bind_all` lalu generate pada widget mana pun.
- Handler bisa menerima `event=None` (dipanggil manual) — selalu pakai
  `getattr(event, ..., default)`.
