from __future__ import annotations

from beceri_ustasi.beceri import Beceri


def test_serilestirme_round_trip():
    b = Beceri(
        ad="Metni Tersine Çevir",
        aciklama="Metni tersine çevirir.",
        ne_zaman="Ters çevirme gerektiğinde.",
        kod="def beceri(girdi):\n    return girdi['metin'][::-1]\n",
        test_kodu="def test():\n    assert beceri({'metin':'ab'}) == 'ba'\n",
        kullanim_sayisi=7,
        etiketler=["metin"],
    )
    metin = b.metne_cevir()
    geri = Beceri.metinden(metin)
    assert geri.ad == b.ad
    assert geri.aciklama == b.aciklama
    assert geri.ne_zaman == b.ne_zaman
    assert geri.kod == b.kod.rstrip()
    assert geri.test_kodu == b.test_kodu.rstrip()
    assert geri.kullanim_sayisi == 7
    assert geri.etiketler == ["metin"]


def test_test_kodusuz_round_trip():
    b = Beceri(
        ad="Basit",
        aciklama="açıklama",
        ne_zaman="ne zaman",
        kod="def beceri(girdi):\n    return 1\n",
    )
    geri = Beceri.metinden(b.metne_cevir())
    assert geri.test_kodu is None
    assert geri.kod == b.kod.rstrip()


def test_dosya_adi_slug():
    b = Beceri(ad="Şu İşi Yap!", aciklama="", ne_zaman="", kod="def beceri(girdi):\n    return 1\n")
    assert b.dosya_adi() == "su_isi_yap.beceri.py"


def test_kaydet_yukle(tmp_path):
    b = Beceri(ad="Test", aciklama="a", ne_zaman="b", kod="def beceri(girdi):\n    return 1\n")
    yol = b.kaydet(tmp_path)
    assert yol.exists()
    geri = Beceri.yukle(yol)
    assert geri.ad == "Test"


def test_cok_uzun_ad_kaydedilebilir(tmp_path):
    # Regresyon: ad='a'*500 olan bir beceri, dosya adı 255 bayt sınırını aşan
    # bir slug üretip 'OSError: File name too long' (errno 63) ile çökerdi.
    # Artık slug kırpıldığı için kaydetme sorunsuz çalışmalı.
    b = Beceri(
        ad="a" * 500,
        aciklama="",
        ne_zaman="",
        kod="def beceri(girdi):\n    return 1\n",
    )
    ad = b.dosya_adi()
    assert len(ad) < 255
    yol = b.kaydet(tmp_path)  # OSError fırlatmamalı
    assert yol.exists()
    geri = Beceri.yukle(yol)
    assert geri.ad == "a" * 500
