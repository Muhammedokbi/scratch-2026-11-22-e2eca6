"""'pdfler' klasorundeki tum PDF'leri zaman sirasina gore tek bir PDF yapar."""
import glob
import os
from datetime import datetime

from pypdf import PdfWriter

KLASOR = os.path.dirname(os.path.abspath(__file__))
dosyalar = sorted(glob.glob(os.path.join(KLASOR, "pdfler", "ekran_*.pdf")))

if not dosyalar:
    print("Birlestirilecek PDF bulunamadi.")
else:
    yazici = PdfWriter()
    for d in dosyalar:
        yazici.append(d)
    cikti = os.path.join(KLASOR, datetime.now().strftime("birlesik_%Y-%m-%d_%H-%M-%S.pdf"))
    with open(cikti, "wb") as f:
        yazici.write(f)
    print(f"{len(dosyalar)} PDF birlestirildi ({len(yazici.pages)} sayfa): {cikti}")
