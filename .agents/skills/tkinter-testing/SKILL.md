---
name: tkinter-testing
description: >
  Testing aplikasi Tkinter: isolasi database via XDG env SEBELUM import config,
  decorator tolerant_grab untuk modal grab yang flaky, event sintetik
  (event_generate/warp) vs input X asli (xdotool) untuk verifikasi wheel, batas
  winfo_containing di headless, dan fakta bahwa membuka koneksi SQLite WAL bisa
  mengubah checksum file tanpa mengubah data (checkpoint). Use saat menulis test
  GUI yang tidak boleh menyentuh data user.
compatibility: Python 3 + Tkinter (Tcl/Tk 8.6), pytest/unittest, Linux/X11 dengan xdotool.
metadata:
  source: prodex (apps/prodex/app/tests/__init__.py, conftest.py)
  version: "1.0"
---

# tkinter-testing

## Kapan dipakai
Saat menulis test untuk aplikasi Tkinter yang menyimpan data (mis. SQLite di
`XDG_DATA_HOME`) — test **tidak boleh pernah menyentuh database user**.

## 1. Isolasi via XDG env SEBELUM import config

`config` membangun path database dari `XDG_DATA_HOME` saat di-import. Maka di
`app/tests/__init__.py`, env harus di-set **sebelum** modul apa pun yang mengimpor
`config`/`app.db`:

```python
"""app/tests/__init__.py — dieksekusi saat package app.tests di-import pertama."""
import atexit, functools, os, shutil, tempfile, unittest
import tkinter as tk

_TEST_HOME = tempfile.mkdtemp(prefix="prodex-tests-")
os.environ["XDG_DATA_HOME"] = _TEST_HOME
os.environ["XDG_CONFIG_HOME"] = _TEST_HOME
os.environ["XDG_CACHE_HOME"] = _TEST_HOME
atexit.register(shutil.rmtree, _TEST_HOME, ignore_errors=True)
```

Test yang memverifikasi isolasi ini (wajib ada):

```python
def test_tests_use_an_isolated_database(self):
    self.assertIn("XDG_DATA_HOME", os.environ)
    self.assertTrue(str(CONFIG.db_path).startswith(os.environ["XDG_DATA_HOME"]))
```

Catatan: `CONFIG.db_path` di prodex adalah **property** yang membaca env saat
**diakses**, jadi selama env di-set sebelum `get_conn()` dipanggil, aman. Kalau
path dibangun saat import (frozen), pastikan import test package terjadi lebih
dulu.

## 2. tolerant_grab: modal grab yang flaky

`BaseDialog.__init__` memanggil `grab_set()`, yang kadang gagal di display yang
sibuk ("grab failed: another application has grab" / "window not viewable").
Jangan jadikan itu error — jadikan skip:

```python
def tolerant_grab(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except tk.TclError as exc:
            if "grab" in str(exc):
                raise unittest.SkipTest(f"transient Tk grab failure: {exc}")
            raise
    return wrapper
```

## 3. Event sintetik vs input X asli

- `widget.event_generate("<Button-5>")` — cukup untuk menguji handler.
- `event_generate(..., warp=True)` — memindahkan pointer X sungguhan.
- Untuk memverifikasi **wheel scroll sungguhan** (hit-test `winfo_containing`),
  di environment headless `winfo_containing` bisa mengembalikan `None` walau
  pointer sudah di-warp. Verifikasi dengan input X asli:

```bash
xdotool mousemove <x_card_tengah> <y_card>
xdotool click 5    # wheel down (Linux)
xdotool click 4    # wheel up
```

- Handler yang membaca `event.x_root/y_root` harus punya fallback
  `winfo_pointerxy()` karena event sintetik sering tidak membawanya.

## 4. Fakta SQLite WAL: checksum bisa berubah tanpa data berubah

Membuka koneksi ke database mode WAL (meski read-only) lalu menutupnya bisa
memicu **checkpoint** yang menulis ulang file `.db` — checksum berubah, tapi
konten logis (rows) identik. Jangan panik mengira data rusak; verifikasi dengan
query isi tabel, bukan checksum file.

## 5. Pola test GUI dasar

```python
class TestSomething(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()                 # jangan tampilkan window saat test
        conn = get_conn()
        conn.execute("DELETE FROM categories")
        conn.execute("DELETE FROM projects")
        conn.commit()

    def tearDown(self):
        self.root.destroy()
```

## Quirk & edge case
- `root.withdraw()` + `root.update()`/`update_idletasks()` dipakai untuk
  memicu layout tanpa menampilkan window.
- Reset state global (mis. bahasa) di `tearDownModule` supaya test tidak
  saling mengotori.
- Jalankan test via runner dua jalur: `python -m pytest app/tests/` dan
  `python -m app.tests` — keduanya harus hijau.
