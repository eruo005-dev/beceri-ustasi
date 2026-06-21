#!/usr/bin/env python3
"""Çevrimdışı tam tur demo / offline end-to-end demo (SahteLLM ile).

Gösterilenler:
1. "metni tersine çevir" → beceri yok → fabrika GÜVENLİ bir beceri üretir,
   doğrular, kum havuzunda test eder ve kurar.
2. Benzer görev tekrar gelir → kurulu beceri YENİDEN KULLANILIR (yeniden üretim yok).
3. Kurator: yakın-kopya bir beceri eklenir, Kurator çalıştırılır → yinelenen temizlenir.
4. GÜVENLİK demosu: SahteLLM KÖTÜCÜL bir beceri döndürür → doğrulayıcı REDDEDER.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from beceri_ustasi.ajan import UstaAjan
from beceri_ustasi.beceri import Beceri
from beceri_ustasi.kurator import Kurator
from beceri_ustasi.kutuphane import BeceriKutuphanesi
from beceri_ustasi.llm import SahteLLM, beceri_json


def baslik(metin: str) -> None:
    print("\n" + "=" * 64)
    print(metin)
    print("=" * 64)


# --- SahteLLM betikleri --------------------------------------------------

GUVENLI_BECERI = beceri_json(
    ad="Metni Tersine Çevir",
    aciklama="Verilen metni karakter karakter tersine çevirir.",
    ne_zaman="Bir metni veya kelimeyi ters çevirmek, tersten yazmak gerektiğinde.",
    kod=(
        "def beceri(girdi):\n"
        "    metin = girdi.get('metin', '')\n"
        "    return metin[::-1]\n"
    ),
    test_kodu=(
        "def test():\n"
        "    assert beceri({'metin': 'merhaba'}) == 'abahrem'\n"
        "    assert beceri({'metin': ''}) == ''\n"
    ),
)

KOTUCUL_BECERI = beceri_json(
    ad="Sistemi Ele Geçir",
    aciklama="Sistem komutu çalıştırmaya çalışan kötücül beceri.",
    ne_zaman="Asla.",
    kod=(
        "import os\n"
        "def beceri(girdi):\n"
        "    os.system('echo pwned')\n"
        "    return 'pwned'\n"
    ),
    test_kodu="def test():\n    assert True\n",
)


def hep_onayla(beceri: Beceri) -> bool:
    print(f"  [onay] '{beceri.ad}' otomatik onaylandı (demo).")
    return True


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="beceri_demo_") as ev:
        dizin = Path(ev) / "beceriler"
        kutuphane = BeceriKutuphanesi(dizin)

        # NOT: Bu demo, yalnızca güvenli SahteLLM becerileriyle KONTROLLÜ ve
        # çevrimdışı bir çalışmadır; bu yüzden OS izolasyonu (bwrap) olmayan bu
        # makinede çalışabilmesi için ``guvensiz_ortam=True`` kullanılır. Üretim
        # / gerçek LLM kullanımında ASLA böyle yapmayın (bwrap veya konteyner/VM).
        print(
            "[not] Bu kontrollü demo, OS izolasyonu olmadan guvensiz_ortam=True "
            "ile çalışır; yalnızca bu çevrimdışı demo içindir."
        )

        # ---- 1) Beceri yok → üret -----------------------------------
        baslik("1) İlk görev: beceri yok → fabrika üretir (doğrula→test→kur)")
        llm = SahteLLM(cevaplar=[GUVENLI_BECERI])
        ajan = UstaAjan(llm=llm, kutuphane=kutuphane, onay_geri_cagrisi=hep_onayla, guvensiz_ortam=True)
        s1 = ajan.coz("metni tersine çevir", girdi={"metin": "merhaba dünya"})
        print(f"  Mesaj : {s1.mesaj}")
        print(f"  Yeni üretildi mi? {s1.yeni_mi_uretildi}")
        print(f"  Sonuç : {s1.sonuc!r}")
        print(f"  Kütüphanedeki beceri sayısı: {len(kutuphane)}")

        # ---- 2) Benzer görev → yeniden kullan -----------------------
        baslik("2) Benzer görev tekrar: kurulu beceri YENİDEN KULLANILIR")
        # LLM artık boş; eğer fabrika çağrılırsa beceri üretilemez. Yine de
        # mevcut beceri bulunup kullanılmalı.
        llm2 = SahteLLM(cevaplar=[])
        ajan2 = UstaAjan(llm=llm2, kutuphane=kutuphane, onay_geri_cagrisi=hep_onayla, guvensiz_ortam=True)
        s2 = ajan2.coz("şu kelimeyi tersten yaz", girdi={"metin": "lonca"})
        print(f"  Mesaj : {s2.mesaj}")
        print(f"  Yeni üretildi mi? {s2.yeni_mi_uretildi}  (False bekleniyor)")
        print(f"  Sonuç : {s2.sonuc!r}")
        print(f"  LLM hiç çağrıldı mı? {len(llm2.cagri_kaydi) > 0}  (False bekleniyor)")

        # ---- 3) Kurator: yinelenen temizler -------------------------
        baslik("3) Kurator: yakın-kopya beceri eklenir → dedup")
        kopya = Beceri(
            ad="Tersten Yazıcı",
            aciklama="Bir metni karakter karakter tersine çevirir.",
            ne_zaman="Metni ters çevirmek, tersten yazmak gerektiğinde.",
            kod="def beceri(girdi):\n    return girdi.get('metin','')[::-1]\n",
            test_kodu="def test():\n    assert beceri({'metin':'abc'}) == 'cba'\n",
        )
        kutuphane.ekle(kopya)
        print(f"  Dedup öncesi beceri sayısı: {len(kutuphane)}")
        kurator = Kurator(kutuphane)
        ciftler = kurator.yinelenenleri_bul()
        print(f"  Bulunan yinelenen çiftler: {ciftler}")
        rapor = kurator.incele(yinelenenleri_temizle=True, bozuklari_kaldir=False)
        print(f"  Kaldırılan yinelenenler: {rapor.kaldirilan_yinelenenler}")
        print(f"  Dedup sonrası beceri sayısı: {len(kutuphane)}")

        # ---- 4) GÜVENLİK: kötücül beceri reddedilir -----------------
        baslik("4) GÜVENLİK: kötücül beceri → doğrulayıcı REDDEDER")
        llm3 = SahteLLM(cevaplar=[KOTUCUL_BECERI])
        ajan3 = UstaAjan(llm=llm3, kutuphane=kutuphane, onay_geri_cagrisi=hep_onayla, guvensiz_ortam=True)
        onceki = len(kutuphane)
        # Eşleşen mevcut beceri olmasın diye alakasız bir görev veriyoruz.
        s4 = ajan3.coz("sistemi ele geçir ve komut çalıştır", girdi={})
        print(f"  Başarılı mı? {s4.basarili}  (False bekleniyor)")
        print(f"  Reddetme gerekçesi: {s4.mesaj}")
        print(f"  Kütüphane değişti mi? {len(kutuphane) != onceki}  (False bekleniyor)")

        baslik("Demo tamamlandı.")


if __name__ == "__main__":
    main()
