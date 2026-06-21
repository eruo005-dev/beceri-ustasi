from __future__ import annotations

from beceri_ustasi.ajan import UstaAjan
from beceri_ustasi.kutuphane import BeceriKutuphanesi
from beceri_ustasi.llm import SahteLLM, beceri_json

GUVENLI = beceri_json(
    ad="Metni Tersine Çevir",
    aciklama="Verilen metni tersine çevirir.",
    ne_zaman="Metni ters çevirmek, tersten yazmak gerektiğinde.",
    kod="def beceri(girdi):\n    return girdi.get('metin','')[::-1]\n",
    test_kodu="def test():\n    assert beceri({'metin':'abc'}) == 'cba'\n",
)


def test_ajan_uretir_sonra_yeniden_kullanir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    llm = SahteLLM([GUVENLI])
    ajan = UstaAjan(llm=llm, kutuphane=k, onay_geri_cagrisi=lambda _b: True, guvensiz_ortam=True)

    # 1. çağrı: beceri yok → üretilir.
    s1 = ajan.coz("metni tersine çevir", girdi={"metin": "merhaba"})
    assert s1.basarili
    assert s1.yeni_mi_uretildi
    assert s1.sonuc == "abahrem"
    assert len(k) == 1
    uretim_cagrilari = len(llm.cagri_kaydi)

    # 2. çağrı: benzer görev → yeniden kullanılır, LLM çağrılmaz.
    s2 = ajan.coz("şu kelimeyi tersten yaz", girdi={"metin": "lonca"})
    assert s2.basarili
    assert not s2.yeni_mi_uretildi
    assert s2.sonuc == "acnol"
    assert len(llm.cagri_kaydi) == uretim_cagrilari  # yeni LLM çağrısı yok
    assert len(k) == 1


def test_kullanim_sayisi_artar(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    ajan = UstaAjan(SahteLLM([GUVENLI]), k, onay_geri_cagrisi=lambda _b: True, guvensiz_ortam=True)
    ajan.coz("metni tersine çevir", girdi={"metin": "a"})
    ajan.coz("metni ters çevir", girdi={"metin": "b"})
    beceri = k.get("Metni Tersine Çevir")
    assert beceri is not None
    assert beceri.kullanim_sayisi == 2


def test_otomatik_kip(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    # Onay yok; otomatik=True ile yine de kurulur ve çalışır.
    ajan = UstaAjan(SahteLLM([GUVENLI]), k, otomatik=True, guvensiz_ortam=True)
    s = ajan.coz("metni tersine çevir", girdi={"metin": "x"})
    assert s.basarili
    assert len(k) == 1
