"""
Ekran PDF
---------
L          -> Kayitli alanlarin ekran goruntusunu alir ve tek bir PDF yapar.
Ctrl+Shift+L -> Yeni alan sec (1, 2 veya daha fazla kare/dikdortgen).
Ctrl+Shift+Q -> Programi kapat.

Secilen alanlar 'alanlar.json' dosyasina kaydedilir, program kapanip
acilsa bile hatirlanir. PDF'ler 'pdfler' klasorune kaydedilir.
"""

import ctypes
import json
import os
import queue
import sys
import threading
import tkinter as tk
from datetime import datetime

try:
    import keyboard
    import mss
    from PIL import Image, ImageEnhance, ImageTk
except ImportError:
    print("Eksik paket var. Once su komutu calistirin:")
    print("    pip install keyboard mss pillow")
    input("Kapatmak icin Enter...")
    sys.exit(1)

# Ekran olcekleme (125%, 150% vb.) olsa bile koordinatlar dogru olsun
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ---------------- Ayarlar ----------------
CEKIM_TUSU = "l"                 # Ekran goruntusu + PDF
SECIM_TUSU = "ctrl+shift+l"      # Alanlari yeniden sec
CIKIS_TUSU = "ctrl+shift+q"      # Programi kapat

KLASOR = os.path.dirname(os.path.abspath(__file__))
AYAR_DOSYASI = os.path.join(KLASOR, "alanlar.json")
PDF_KLASORU = os.path.join(KLASOR, "pdfler")
# -----------------------------------------

olaylar = queue.Queue()
secim_acik = False


def bip(tur="ok"):
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_OK if tur == "ok" else winsound.MB_ICONHAND)
    except Exception:
        pass


def alanlari_yukle():
    if not os.path.exists(AYAR_DOSYASI):
        return []
    try:
        with open(AYAR_DOSYASI, "r", encoding="utf-8") as f:
            return json.load(f).get("alanlar", [])
    except Exception:
        return []


def alanlari_kaydet(alanlar):
    with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
        json.dump({"alanlar": alanlar}, f, indent=2)


def pdf_yap(alanlar):
    """Her alan PDF'te ayri bir sayfa olur."""
    if not alanlar:
        print("Kayitli alan yok. Once Ctrl+Shift+L ile alan secin.")
        bip("hata")
        return
    os.makedirs(PDF_KLASORU, exist_ok=True)
    resimler = []
    with mss.mss() as sct:
        for a in alanlar:
            kare = sct.grab({"left": a["x"], "top": a["y"],
                             "width": a["w"], "height": a["h"]})
            resimler.append(Image.frombytes("RGB", kare.size, kare.rgb))
    ad = datetime.now().strftime("ekran_%Y-%m-%d_%H-%M-%S.pdf")
    yol = os.path.join(PDF_KLASORU, ad)
    resimler[0].save(yol, "PDF", resolution=100.0, save_all=True,
                     append_images=resimler[1:])
    print(f"PDF kaydedildi ({len(resimler)} sayfa): {yol}")
    bip("ok")


class AlanSecici:
    """Tum ekrani dondurup ustune kare/dikdortgen cizdirir."""

    def __init__(self, root, bitince):
        self.bitince = bitince
        with mss.mss() as sct:
            mon = sct.monitors[0]  # tum ekranlar birlikte
            kare = sct.grab(mon)
        self.ox, self.oy = mon["left"], mon["top"]
        img = Image.frombytes("RGB", kare.size, kare.rgb)
        karanlik = ImageEnhance.Brightness(img).enhance(0.55)

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.geometry(f"{mon['width']}x{mon['height']}+{mon['left']}+{mon['top']}")

        self.cv = tk.Canvas(self.win, highlightthickness=0, cursor="cross",
                            width=mon["width"], height=mon["height"])
        self.cv.pack(fill="both", expand=True)
        self.tk_img = ImageTk.PhotoImage(karanlik)
        self.img = img  # secilen yerler parlak gorunsun
        self.cv.create_image(0, 0, image=self.tk_img, anchor="nw")

        self.alanlar = []      # (x1, y1, x2, y2) canvas koordinati
        self.cizimler = []     # her alan icin canvas nesneleri
        self.bas = None
        self.gecici = None

        self.cv.create_text(
            20, 20, anchor="nw", fill="white", font=("Segoe UI", 16, "bold"),
            text="Fareyle kare cizin (birden fazla olabilir)   |   "
                 "Enter: Kaydet   |   Geri / Sag tik: Son kareyi sil   |   Esc: Iptal")

        self.cv.bind("<ButtonPress-1>", self.basla)
        self.cv.bind("<B1-Motion>", self.surukle)
        self.cv.bind("<ButtonRelease-1>", self.birak)
        self.cv.bind("<Button-3>", lambda e: self.geri_al())
        self.win.bind("<BackSpace>", lambda e: self.geri_al())
        self.win.bind("<Return>", lambda e: self.kapat(True))
        self.win.bind("<Escape>", lambda e: self.kapat(False))

        self.win.focus_force()
        self.win.grab_set()

    def basla(self, e):
        self.bas = (e.x, e.y)
        self.gecici = self.cv.create_rectangle(e.x, e.y, e.x, e.y,
                                               outline="#00ff66", width=2, dash=(4, 2))

    def surukle(self, e):
        if self.bas:
            self.cv.coords(self.gecici, *self.bas, e.x, e.y)

    def birak(self, e):
        if not self.bas:
            return
        x1, y1 = self.bas
        x2, y2 = e.x, e.y
        self.cv.delete(self.gecici)
        self.bas = None
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        if x2 - x1 < 10 or y2 - y1 < 10:
            return  # cok kucuk, tiklama sayilir
        no = len(self.alanlar) + 1
        kirp = ImageTk.PhotoImage(self.img.crop((x1, y1, x2, y2)))
        nesneler = [
            self.cv.create_image(x1, y1, image=kirp, anchor="nw"),
            self.cv.create_rectangle(x1, y1, x2, y2, outline="#00ff66", width=3),
            self.cv.create_text(x1 + 8, y1 + 6, anchor="nw", text=str(no),
                                fill="#00ff66", font=("Segoe UI", 20, "bold")),
        ]
        self.alanlar.append((x1, y1, x2, y2))
        self.cizimler.append((nesneler, kirp))

    def geri_al(self):
        if self.alanlar:
            self.alanlar.pop()
            nesneler, _ = self.cizimler.pop()
            for n in nesneler:
                self.cv.delete(n)

    def kapat(self, kaydet):
        sonuc = None
        if kaydet and self.alanlar:
            sonuc = [{"x": x1 + self.ox, "y": y1 + self.oy,
                      "w": x2 - x1, "h": y2 - y1}
                     for x1, y1, x2, y2 in self.alanlar]
        self.win.grab_release()
        self.win.destroy()
        self.bitince(sonuc)


def main():
    root = tk.Tk()
    root.withdraw()

    def secim_bitti(sonuc):
        global secim_acik
        secim_acik = False
        if sonuc:
            alanlari_kaydet(sonuc)
            print(f"{len(sonuc)} alan kaydedildi. Artik '{CEKIM_TUSU.upper()}' "
                  f"tusuna basinca bu alanlar PDF olacak.")
            bip("ok")
        else:
            print("Secim iptal edildi, eski alanlar korunuyor.")

    def secimi_ac():
        global secim_acik
        if secim_acik:
            return
        secim_acik = True
        AlanSecici(root, secim_bitti)

    def kuyrugu_kontrol():
        try:
            while True:
                olay = olaylar.get_nowait()
                if olay == "cek" and not secim_acik:
                    try:
                        pdf_yap(alanlari_yukle())
                    except Exception as hata:
                        print("Hata:", hata)
                        bip("hata")
                elif olay == "sec":
                    secimi_ac()
                elif olay == "cikis":
                    root.destroy()
                    return
        except queue.Empty:
            pass
        root.after(50, kuyrugu_kontrol)

    keyboard.add_hotkey(CEKIM_TUSU, lambda: olaylar.put("cek"))
    keyboard.add_hotkey(SECIM_TUSU, lambda: olaylar.put("sec"))
    keyboard.add_hotkey(CIKIS_TUSU, lambda: olaylar.put("cikis"))

    print("=== Ekran PDF calisiyor ===")
    print(f"  {CEKIM_TUSU.upper():14} -> Ekran goruntusu al ve PDF yap")
    print(f"  {SECIM_TUSU.title():14} -> Alanlari yeniden sec")
    print(f"  {CIKIS_TUSU.title():14} -> Kapat")
    print(f"  PDF klasoru: {PDF_KLASORU}")

    alanlar = alanlari_yukle()
    if alanlar:
        print(f"  Hatirlanan alan sayisi: {len(alanlar)}")
    else:
        print("  Henuz alan yok, secim ekrani aciliyor...")
        root.after(300, secimi_ac)

    root.after(50, kuyrugu_kontrol)
    root.mainloop()
    keyboard.unhook_all()


if __name__ == "__main__":
    main()
