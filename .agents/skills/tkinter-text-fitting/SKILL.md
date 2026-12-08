---
name: tkinter-text-fitting
description: >
  Text fitting di Tkinter (tidak ada ellipsis/clamp bawaan): EllipsisLabel untuk
  satu baris + "...", WrapEllipsisLabel untuk wrap + clamp N baris + "...",
  re-fit pada setiap <Configure> karena lebar widget tidak diketahui saat build,
  pengukuran dengan font.measure, dan tooltip (HTML title semantics) yang selalu
  memuat teks penuh. Use saat teks pada card/label terpotong di kolom sempit.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6). Semua platform.
metadata:
  source: prodex (apps/prodex/app/ui/components.py)
  version: "1.0"
---

# tkinter-text-fitting

## Kapan dipakai
Saat teks pada card/label terpotong di kolom sempit (grid 3+ kolom), atau saat
kamu butuh perilaku CSS `text-overflow: ellipsis` / `-webkit-line-clamp` yang
**tidak ada** di Tkinter.

## Prinsip utama
Sebuah card tidak tahu lebar akhirnya saat dibangun (card full-width di list vs
kolom sempit di grid), jadi teks harus **di-fit ulang pada setiap `<Configure>`**.
Teks penuh selalu ada di tooltip.

## EllipsisLabel — satu baris + "..."

```python
class EllipsisLabel(ttk.Label):
    ELLIPSIS = "..."

    def __init__(self, parent, text="", **kwargs):
        self.full_text = text
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)          # teks penuh selalu di tooltip

    def _fit_one_line(self, text, width):
        if self._font.measure(text) <= width:
            return text
        room = width - self._font.measure(self.ELLIPSIS)
        cut = len(text)
        while cut > 0 and self._font.measure(text[:cut]) > room:
            cut -= 1
        return text[:cut].rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        fitted = self._fit_one_line(self.full_text, event.width)
        if self.cget("text") != fitted:
            self.configure(text=fitted)
```

## WrapEllipsisLabel — wrap, lalu clamp max_lines + "..."

```python
class WrapEllipsisLabel(ttk.Label):
    ELLIPSIS = "..."

    def __init__(self, parent, text="", max_lines=3, **kwargs):
        self.full_text = text
        self.max_lines = max(1, max_lines)
        kwargs.setdefault("justify", tk.LEFT)
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)

    def _wrap(self, text, width):
        # pecah per paragraf, lalu per kata; kata yang lebih panjang dari width
        # dipotong (long-word break)
        lines = []
        for paragraph in text.split("\n"):
            current = ""
            for word in paragraph.split(" "):
                while len(word) > 1 and self._font.measure(word) > width:
                    take = len(word)
                    while take > 1 and self._font.measure(word[:take]) > width:
                        take -= 1
                    if current:
                        lines.append(current); current = ""
                    lines.append(word[:take]); word = word[take:]
                candidate = f"{current} {word}" if current else word
                if current and self._font.measure(candidate) > width:
                    lines.append(current); current = word
                else:
                    current = candidate
            lines.append(current)
        return lines or [""]

    def _clamp_last_line(self, line, width):
        room = width - self._font.measure(self.ELLIPSIS)
        trimmed = line
        while trimmed and self._font.measure(trimmed) > room:
            trimmed = trimmed[:-1]
        return trimmed.rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        lines = self._wrap(self.full_text, event.width)
        if len(lines) > self.max_lines:
            kept = lines[:self.max_lines]
            kept[-1] = self._clamp_last_line(kept[-1], event.width)
            lines = kept
        fitted = "\n".join(lines)
        if self.cget("text") != fitted:
            self.configure(text=fitted)
```

## ToolTip sederhana (HTML `title` semantics)

```python
class ToolTip:
    def __init__(self, widget, text, delay=500):
        self.widget, self.text, self.delay = widget, text, delay
        self.tip_window = None
        self.id = None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._hide)
        widget.bind("<ButtonPress>", self._hide)
        widget.bind("<Destroy>", self._unschedule)   # widget bisa di-destroy saat tip pending

    def _schedule(self, event=None):
        self._unschedule()
        self.id = self.widget.after(self.delay, self._show)

    def _unschedule(self, event=None):
        if self.id:
            try:
                self.widget.after_cancel(self.id)
            except tk.TclError:
                pass                            # widget sudah hilang
            self.id = None

    def _show(self):
        if self.tip_window:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text, relief="solid", borderwidth=1, padx=8, pady=4).pack()
        self.tip_window = tw

    def _hide(self, event=None):
        self._unschedule()
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None
```

## Quirk & edge case
- Ukur teks dengan `tkfont.Font(...).measure(text)` — jangan menebak dari
  `len(text)`; lebar karakter proporsional.
- Selalu skip `event.width <= 1` (widget belum ter-layout) untuk menghindari
  loop `<Configure>` tak berujung.
- Simpan teks asli di `self.full_text`; yang ditampilkan (`cget("text")`) adalah
  hasil fit. Jangan fit dari teks yang sudah terpotong.
- Untuk label yang bisa wrap (`wraplength`), reset `wraplength=0` sebelum
  mengukur `winfo_reqwidth()`.
- `after_cancel` bisa melempar `TclError` kalau widget sudah di-destroy —
  tangkap, jangan biarkan crash.
