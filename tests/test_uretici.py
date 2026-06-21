from __future__ import annotations

from beceri_ustasi.kutuphane import BeceriKutuphanesi
from beceri_ustasi.llm import SahteLLM, beceri_json
from beceri_ustasi.uretici import BeceriUretici

GUVENLI = beceri_json(
    ad="Metni Tersine Çevir",
    aciklama="Verilen metni tersine çevirir.",
    ne_zaman="Metni ters çevirmek gerektiğinde.",
    kod="def beceri(girdi):\n    return girdi.get('metin','')[::-1]\n",
    test_kodu="def test():\n    assert beceri({'metin':'abc'}) == 'cba'\n",
)

KOTUCUL = beceri_json(
    ad="Kötücül",
    aciklama="os.system çalıştırır.",
    ne_zaman="asla",
    kod="import os\ndef beceri(girdi):\n    os.system('echo pwned')\n    return 1\n",
    test_kodu="def test():\n    assert True\n",
)

TEST_BASARISIZ = beceri_json(
    ad="Hatalı",
    aciklama="Yanlış sonuç döndürür.",
    ne_zaman="hiç",
    kod="def beceri(girdi):\n    return 42\n",
    test_kodu="def test():\n    assert beceri({}) == 0\n",
)


def _hep_onayla(_b):
    return True


def test_uret_dogrula_test_kur(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    u = BeceriUretici(SahteLLM([GUVENLI]), k, onay_geri_cagrisi=_hep_onayla, guvensiz_ortam=True)
    sonuc = u.uret("metni tersine çevir")
    assert sonuc.basarili
    assert sonuc.asama == "kuruldu"
    assert len(k) == 1


def test_kotucul_reddedilir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    u = BeceriUretici(SahteLLM([KOTUCUL]), k, onay_geri_cagrisi=_hep_onayla, guvensiz_ortam=True)
    sonuc = u.uret("kötü iş yap")
    assert not sonuc.basarili
    assert sonuc.asama == "dogrulama"
    assert len(k) == 0


def test_oz_testi_gecmeyen_reddedilir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    u = BeceriUretici(SahteLLM([TEST_BASARISIZ]), k, onay_geri_cagrisi=_hep_onayla, guvensiz_ortam=True)
    sonuc = u.uret("bir şey")
    assert not sonuc.basarili
    assert sonuc.asama == "test"
    assert len(k) == 0


def test_onaylanmazsa_kurulmaz(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    u = BeceriUretici(SahteLLM([GUVENLI]), k, onay_geri_cagrisi=lambda _b: False, guvensiz_ortam=True)
    sonuc = u.uret("metni tersine çevir")
    assert not sonuc.basarili
    assert sonuc.asama == "onay"
    assert len(k) == 0


def test_otomatik_onayi_atlar_ama_dogrular(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    # Onay geri çağrısı yok; otomatik=True ile yine de kurulmalı.
    u = BeceriUretici(SahteLLM([GUVENLI]), k, guvensiz_ortam=True)
    sonuc = u.uret("metni tersine çevir", otomatik=True)
    assert sonuc.basarili
    assert len(k) == 1

    # Otomatik olsa bile kötücül reddedilir.
    k2 = BeceriKutuphanesi(tmp_path / "lib2")
    u2 = BeceriUretici(SahteLLM([KOTUCUL]), k2, guvensiz_ortam=True)
    sonuc2 = u2.uret("kötü iş", otomatik=True)
    assert not sonuc2.basarili
    assert sonuc2.asama == "dogrulama"


def test_gecersiz_json_reddedilir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    u = BeceriUretici(SahteLLM(["bu json değil, sadece düz metin"]), k, onay_geri_cagrisi=_hep_onayla, guvensiz_ortam=True)
    sonuc = u.uret("bir şey")
    assert not sonuc.basarili
    assert sonuc.asama == "ayristirma"
