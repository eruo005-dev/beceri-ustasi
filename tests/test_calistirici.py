from __future__ import annotations

from beceri_ustasi.calistirici import KumHavuzu


def test_guvenli_beceri_calisir():
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = "def beceri(girdi):\n    return girdi['metin'][::-1]\n"
    sonuc = kum.calistir(kod, {"metin": "merhaba"})
    assert sonuc.basarili
    assert sonuc.sonuc == "abahrem"


def test_izinli_modul_calisir():
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = "import math\ndef beceri(girdi):\n    return math.factorial(girdi['n'])\n"
    sonuc = kum.calistir(kod, {"n": 5})
    assert sonuc.basarili
    assert sonuc.sonuc == 120


def test_dogrulama_kapisi_once_calisir():
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = "import os\ndef beceri(girdi):\n    return os.getcwd()\n"
    sonuc = kum.calistir(kod, {})
    assert not sonuc.basarili
    assert sonuc.hata_turu == "dogrulama"


def test_zaman_asimi_uygulanir():
    kum = KumHavuzu(zaman_asimi=0.6, guvensiz_ortam=True)
    # Sonsuz döngü; while/AST izinli olduğundan doğrulamayı geçer ama timeout olur.
    kod = "def beceri(girdi):\n    x = 0\n    while True:\n        x += 1\n    return x\n"
    sonuc = kum.calistir(kod, {})
    assert not sonuc.basarili
    assert sonuc.hata_turu == "zaman_asimi"


def test_cokme_yakalanir():
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = "def beceri(girdi):\n    return 1 / 0\n"
    sonuc = kum.calistir(kod, {})
    assert not sonuc.basarili
    assert sonuc.hata_turu == "cokme"


def test_jail_disina_yazma_engellenir():
    # Beceri, sağlanan acik_dosya yardımcısıyla bile jail dışına çıkamaz.
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = (
        "def beceri(girdi):\n"
        "    f = acik_dosya('../../kacak.txt', 'w')\n"
        "    f.write('x')\n"
        "    f.close()\n"
        "    return 'yazdim'\n"
    )
    sonuc = kum.calistir(kod, {})
    # acik_dosya YASAKLI_ISIMLER'de 'open' değil ama bir isim; doğrulama 'open'
    # içermediği için geçer; çalışma sırasında PermissionError ile çöker.
    assert not sonuc.basarili
    assert sonuc.hata_turu == "cokme"


def test_jail_icinde_yazma_calisir():
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = (
        "def beceri(girdi):\n"
        "    f = acik_dosya('cikti.txt', 'w')\n"
        "    f.write('selam')\n"
        "    f.close()\n"
        "    g = acik_dosya('cikti.txt', 'r')\n"
        "    veri = g.read()\n"
        "    g.close()\n"
        "    return veri\n"
    )
    sonuc = kum.calistir(kod, {})
    assert sonuc.basarili
    assert sonuc.sonuc == "selam"


def test_bool_kestirmesi():
    kum = KumHavuzu(guvensiz_ortam=True)
    sonuc = kum.calistir("def beceri(girdi):\n    return 1\n", {})
    assert bool(sonuc) is True


def test_buyuk_sonuc_boyut_siniri():
    # Regresyon (DoS): Devasa bir sonuç döndüren beceri, JSON serileştirme ve
    # istemci çözümlemesinde belleği şişirip çökme yaratabilirdi. Boyut sınırı
    # küçük tutulduğunda 'boyut_asildi' hatası dönmeli; çökme/OOM olmamalı.
    kum = KumHavuzu(azami_sonuc_boyutu=1024, guvensiz_ortam=True)  # 1 KiB
    kod = "def beceri(girdi):\n    return {str(i): i for i in range(500000)}\n"
    sonuc = kum.calistir(kod, {})
    assert not sonuc.basarili
    assert sonuc.hata_turu == "boyut_asildi"


def test_buyuk_sonuc_varsayilan_sinir():
    # Varsayılan ~10 MiB sınırla, 1 milyon girişli sözlük (~17 MB) reddedilmeli.
    kum = KumHavuzu(guvensiz_ortam=True)
    kod = "def beceri(girdi):\n    return {str(i): i for i in range(1000000)}\n"
    sonuc = kum.calistir(kod, {})
    assert not sonuc.basarili
    assert sonuc.hata_turu == "boyut_asildi"


def test_sinir_altinda_sonuc_calisir():
    # Boyut sınırının altındaki normal bir sonuç sorunsuz dönmeli (regresyon yok).
    kum = KumHavuzu(azami_sonuc_boyutu=10 * 1024, guvensiz_ortam=True)
    kod = "def beceri(girdi):\n    return {'mesaj': 'kisa sonuc', 'deger': 42}\n"
    sonuc = kum.calistir(kod, {})
    assert sonuc.basarili
    assert sonuc.sonuc == {"mesaj": "kisa sonuc", "deger": 42}
