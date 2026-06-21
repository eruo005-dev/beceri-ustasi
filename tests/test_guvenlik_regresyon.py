"""Güvenlik regresyon testleri / security regression tests.

ÖNEMLİ: AST doğrulayıcı + kısıtlı ad alanı bir GÜVENLİK SINIRI DEĞİLDİR; yalnızca
en iyi çaba SERTLEŞTİRME (hardening) katmanlarıdır. İzin verilen "zararsız"
modüller bile (örn. ``random._os`` gerçek ``os``'tur) os/sys'i yeniden dışa
aktarıp doğrulayıcıyı atlatabilir (canlı RCE). GERÇEK sınır, ``calistirici.py``
içindeki OS-düzeyi izolasyondur ve araç VARSAYILAN OLARAK KAPALI-DURUMDADIR
(fail-closed): OS izolasyonu (bwrap) yoksa ve ``guvensiz_ortam=True`` açıkça
verilmediyse hiçbir üretilen kod çalıştırılmaz.

Aşağıdaki testler iki şeyi doğrular:
  1) KAPALI-DURUM (fail-closed): bayraksız ``KumHavuzu()`` ve bwrap yoksa hiçbir
     beceri çalışmaz (``izolasyon_yok``); kod ASLA yürütülmez.
  2) Sertleştirme: doğrulayıcı artık os/sys sızdıran modülleri (random, datetime,
     fractions, collections, typing) ve içe aktarılmamış tehlikeli adları reddeder;
     ad alanı kısıtlamaları (savunma derinliği) korunur.
"""
from __future__ import annotations

import pytest

from beceri_ustasi import calistirici
from beceri_ustasi.calistirici import KumHavuzu
from beceri_ustasi.dogrulayici import guvenli_mi


@pytest.mark.parametrize("ad", ["os", "sys", "subprocess", "socket", "shutil", "__builtins__"])
def test_dogrulayici_iceaktarilmamis_tehlikeli_adi_reddeder(ad: str) -> None:
    """`os.system(...)` gibi içe aktarılmamış tehlikeli ad referansı reddedilmeli."""
    kod = "def beceri(girdi):\n    return %s\n" % ad
    guvenli, sebep = guvenli_mi(kod)
    assert not guvenli, f"{ad!r} adı reddedilmeliydi"
    assert ad in sebep


def test_dogrulayici_import_olmadan_os_system_reddeder() -> None:
    kod = "def beceri(girdi):\n    return os.system('echo PWNED')\n"
    guvenli, sebep = guvenli_mi(kod)
    assert not guvenli
    assert "os" in sebep


def test_uctan_uca_kotucul_beceri_dogrulamada_engellenir() -> None:
    r = KumHavuzu().calistir("def beceri(girdi):\n    return os.getcwd()\n", {})
    assert not r.basarili
    assert r.hata_turu == "dogrulama"


def test_savunma_derinligi_dogrulayici_atlansa_bile_os_yok(monkeypatch) -> None:
    """Doğrulayıcı atlatılsa bile beceri ad alanında ``os`` bulunmamalı.

    `guvenli_mi`'yi her zaman güvenli döndürecek şekilde yamalayıp, kötücül bir
    beceriyi çalıştırıyoruz. Kısıtlı ad alanı sayesinde ``os`` tanımsızdır:
    komut ÇALIŞMAZ; bunun yerine NameError ile çöker.
    """
    monkeypatch.setattr(calistirici, "guvenli_mi", lambda kod: (True, ""))
    r = KumHavuzu(guvensiz_ortam=True).calistir("def beceri(girdi):\n    return os.system('echo PWNED')\n", {})
    assert not r.basarili
    assert r.hata_turu == "cokme"
    assert "os" in r.hata  # "name 'os' is not defined"


def test_savunma_derinligi_tehlikeli_yerlesikler_ad_alaninda_yok(monkeypatch) -> None:
    """Doğrulayıcı atlatılsa bile ``open``/``eval`` gibi yerleşikler erişilemez."""
    monkeypatch.setattr(calistirici, "guvenli_mi", lambda kod: (True, ""))
    for ifade in ("open('/etc/passwd')", "eval('1+1')", "__import__('os')"):
        r = KumHavuzu(guvensiz_ortam=True).calistir("def beceri(girdi):\n    return %s\n" % ifade, {})
        assert not r.basarili, f"{ifade} erişilebilir olmamalı"
        assert r.hata_turu == "cokme"


def test_kisitli_import_sadece_izinli_modullere_izin_verir(monkeypatch) -> None:
    """Kısıtlı ``__import__``: ``import math`` çalışır, ``import os`` çalışmaz."""
    monkeypatch.setattr(calistirici, "guvenli_mi", lambda kod: (True, ""))
    iyi = KumHavuzu(guvensiz_ortam=True).calistir("def beceri(girdi):\n    import math\n    return math.sqrt(16)\n", {})
    assert iyi.basarili and iyi.sonuc == 4
    kotu = KumHavuzu(guvensiz_ortam=True).calistir("def beceri(girdi):\n    import os\n    return 1\n", {})
    assert not kotu.basarili and kotu.hata_turu == "cokme"


# --- KAPALI-DURUM (fail-closed) — GERÇEK güvenlik sınırı ---

def test_bayraksiz_kumhavuzu_kapali_durumdadir(monkeypatch) -> None:
    """OS izolasyonu (bwrap) yokken ve bayraksız ``KumHavuzu()`` ile hiçbir kod
    çalıştırılmaz: ``izolasyon_yok`` döner ve beceri ASLA yürütülmez.

    Bu testte, makinede ``bwrap`` bulunsa bile davranış belirleyici olsun diye
    ``_BWRAP``'i ``None`` yamalıyoruz (bu makinede zaten None'dur)."""
    monkeypatch.setattr(calistirici, "_BWRAP", None)
    # Doğrulamayı geçen, tamamen zararsız bir beceri bile çalışmamalı.
    r = KumHavuzu().calistir("def beceri(girdi):\n    return 1 + 1\n", {})
    assert not r.basarili
    assert r.hata_turu == "izolasyon_yok"
    # Yan kanıt: kod yürütülmediği için sonuç da yoktur.
    assert r.sonuc is None


def test_kapali_durum_kotucul_kodu_yurutmez(monkeypatch) -> None:
    """Doğrulayıcı yamalanıp atlatılsa bile, bayraksız + bwrapsız KumHavuzu kodu
    ÇALIŞTIRMAZ (izolasyon_yok) — yani savunma derinliğinden ÖNCE durur."""
    monkeypatch.setattr(calistirici, "_BWRAP", None)
    monkeypatch.setattr(calistirici, "guvenli_mi", lambda kod: (True, ""))
    r = KumHavuzu().calistir("def beceri(girdi):\n    return os.system('echo PWNED')\n", {})
    assert not r.basarili
    assert r.hata_turu == "izolasyon_yok"


# --- Doğrulayıcı artık os/sys sızdıran modülleri reddeder ---

@pytest.mark.parametrize("modul", ["random", "datetime", "fractions", "collections", "typing"])
def test_dogrulayici_os_sys_sizdiran_modulleri_reddeder(modul: str) -> None:
    """Eskiden izinli olan ama os/sys'i yeniden dışa aktaran modüller (örn.
    ``random._os`` gerçek os'tur) artık izin listesinde değildir → reddedilir."""
    kod = "def beceri(girdi):\n    import %s\n    return 1\n" % modul
    guvenli, sebep = guvenli_mi(kod)
    assert not guvenli, f"{modul!r} artık reddedilmeli (os/sys sızıntısı)"
    assert sebep


def test_dogrulayici_random_os_popen_reddeder() -> None:
    """Canlı RCE: ``random._os.popen('id')``. ``random`` artık izinli olmadığı
    için doğrulama aşamasında reddedilir (çalıştırılmaya bile sıra gelmez)."""
    kod = "def beceri(girdi):\n    import random\n    return random._os.getcwd()\n"
    guvenli, sebep = guvenli_mi(kod)
    assert not guvenli
    assert "random" in sebep


@pytest.mark.parametrize("oznitelik", ["gi_frame", "f_builtins", "f_globals", "f_back", "tb_frame", "cr_frame"])
def test_dogrulayici_cerceve_icgozlem_reddeder(oznitelik: str) -> None:
    """Dunder OLMAYAN çerçeve/üreteç iç-gözlem öznitelikleri de reddedilir
    (örn. ``(x for x in []).gi_frame.f_builtins``)."""
    kod = "def beceri(girdi):\n    g = (x for x in [])\n    return g.%s\n" % oznitelik
    guvenli, sebep = guvenli_mi(kod)
    assert not guvenli, f"{oznitelik!r} reddedilmeliydi"
    assert oznitelik in sebep
