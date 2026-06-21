from __future__ import annotations

from beceri_ustasi.beceri import Beceri
from beceri_ustasi.kurator import Kurator
from beceri_ustasi.kutuphane import BeceriKutuphanesi


def _ters(ad, kullanim=0):
    return Beceri(
        ad=ad,
        aciklama="Verilen metni karakter karakter tersine çevirir.",
        ne_zaman="Metni ters çevirmek, tersten yazmak gerektiğinde.",
        kod="def beceri(girdi):\n    return girdi.get('metin','')[::-1]\n",
        test_kodu="def test():\n    assert beceri({'metin':'ab'}) == 'ba'\n",
        kullanim_sayisi=kullanim,
    )


def test_yinelenenleri_bulur(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ters("Ters A"))
    k.ekle(_ters("Ters B"))
    kurator = Kurator(k)
    ciftler = kurator.yinelenenleri_bul()
    assert len(ciftler) == 1


def test_dedup_kullanilani_tutar(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ters("Ters Az", kullanim=1))
    k.ekle(_ters("Ters Cok", kullanim=9))
    kurator = Kurator(k)
    kaldirilan = kurator.yinelenenleri_temizle()
    assert kaldirilan == ["Ters Az"]
    assert "Ters Cok" in k
    assert len(k) == 1


def test_bozuk_budama(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    # Öz-testi başarısız olan (kum havuzunda assert patlayan) beceri.
    bozuk = Beceri(
        ad="Bozuk",
        aciklama="Yanlış sonuç.",
        ne_zaman="hiç",
        kod="def beceri(girdi):\n    return 1\n",
        test_kodu="def test():\n    assert beceri({}) == 999\n",
    )
    k.ekle(bozuk)
    k.ekle(_ters("Saglam"))
    kurator = Kurator(k, guvensiz_ortam=True)
    assert kurator.bozuklari_bul() == ["Bozuk"]
    kaldirilan = kurator.buda(bozuklari_kaldir=True)
    assert kaldirilan == ["Bozuk"]
    assert "Saglam" in k


def test_kullanilmayanlari_bulur(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ters("Hic", kullanim=0))
    k.ekle(_ters("Bir Kez", kullanim=1))
    # Bunlar yinelenen; sadece kullanılmayan tespitini test edelim (dedup'sız).
    kurator = Kurator(k)
    assert kurator.kullanilmayanlari_bul() == ["Hic"]


def test_incele_raporu(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ters("Ters 1", kullanim=5))
    k.ekle(_ters("Ters 2", kullanim=0))
    kurator = Kurator(k)
    rapor = kurator.incele(yinelenenleri_temizle=True, bozuklari_kaldir=True)
    assert rapor.kaldirilan_yinelenenler == ["Ters 2"]
    assert len(k) == 1
