from __future__ import annotations

from beceri_ustasi.beceri import Beceri
from beceri_ustasi.kutuphane import BeceriKutuphanesi


def _ornek_beceri(ad="Metni Tersine Çevir"):
    return Beceri(
        ad=ad,
        aciklama="Verilen metni tersine çevirir.",
        ne_zaman="Bir metni ters çevirmek, tersten yazmak gerektiğinde.",
        kod="def beceri(girdi):\n    return girdi['metin'][::-1]\n",
        test_kodu="def test():\n    assert beceri({'metin':'ab'}) == 'ba'\n",
    )


def test_ekle_listele(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    assert len(k) == 0
    k.ekle(_ornek_beceri())
    assert len(k) == 1
    assert "Metni Tersine Çevir" in k


def test_kaydet_yukle_round_trip(tmp_path):
    dizin = tmp_path / "lib"
    k = BeceriKutuphanesi(dizin)
    b = _ornek_beceri()
    b.kullanim_sayisi = 3
    b.etiketler = ["metin", "ters"]
    k.ekle(b)

    # Diskten yeniden yükle.
    k2 = BeceriKutuphanesi(dizin)
    yuklenen = k2.get("Metni Tersine Çevir")
    assert yuklenen is not None
    assert yuklenen.kod == b.kod.rstrip()
    assert yuklenen.test_kodu == b.test_kodu.rstrip()
    assert yuklenen.kullanim_sayisi == 3
    assert yuklenen.etiketler == ["metin", "ters"]


def test_kaldir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ornek_beceri())
    assert k.kaldir("Metni Tersine Çevir")
    assert len(k) == 0
    assert list((tmp_path / "lib").glob("*.beceri.py")) == []


def test_bul_eslesir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ornek_beceri())
    bulunan = k.bul("şu kelimeyi tersten yaz")
    assert bulunan is not None
    assert bulunan.ad == "Metni Tersine Çevir"


def test_bul_alakasiz_gorev_none(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ornek_beceri())
    assert k.bul("hava durumunu getir ve sıcaklığı söyle") is None


def test_bul_turkce_buyuk_harf_duyarsiz(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(_ornek_beceri())
    # "TERSTEN" Türkçe küçültme ile "tersten" olmalı.
    assert k.bul("METNİ TERSTEN YAZ") is not None


# --- Regresyon: ASCII/Türkçe normalleştirme uyumsuzluğu (yanlış-negatif) ---
def test_bul_ascii_turkce_eslesir(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(
        Beceri(
            ad="Soru Cevap",
            aciklama="Soru için cevap üretir.",
            ne_zaman="Bir soruya cevap gerektiğinde.",
            kod="def beceri(girdi):\n    return girdi['soru']\n",
        )
    )
    # Türkçe yazımla eklenen beceri, ASCII yazımlı sorguyla da bulunmalı.
    assert k.bul("soru icin cevap") is not None
    assert k.bul("soru için cevap") is not None


# --- Regresyon: yalnızca durdurma sözcüklü sorgular sessizce sonuçsuz kalmamalı ---
def test_bul_yalnizca_durdurma_sozcugu_sessiz_basarisiz_olmaz(tmp_path):
    k = BeceriKutuphanesi(tmp_path / "lib")
    k.ekle(
        Beceri(
            ad="Koşul Aracı",
            aciklama="Bir şey için gerekli olduğunda çalışır.",
            ne_zaman="Bir veya birden çok koşul için.",
            kod="def beceri(girdi):\n    return 1\n",
        )
    )
    # 'için' tek başına bir durdurma sözcüğüdür; eskiden bu sorgu sessizce
    # None dönerdi. Artık durdurma-sözcüklü yedek arama eşleşme bulabilmeli.
    assert k.bul("için") is not None


# --- Regresyon: boş/güvensiz kodlu beceri yüklenmemeli (veri bozulması) ---
def test_yukle_bos_kodlu_beceri_atlar(tmp_path):
    dizin = tmp_path / "lib"
    dizin.mkdir(parents=True, exist_ok=True)
    # Başlıkta 'kod': '' olan elle hazırlanmış bir .beceri.py dosyası.
    bozuk = dizin / "bos.beceri.py"
    bozuk.write_text(
        "# === BECERI-USTASI BAŞLIK ===\n"
        '# {\n'
        '#   "ad": "Bos Beceri",\n'
        '#   "aciklama": "boş",\n'
        '#   "ne_zaman": "",\n'
        '#   "olusturulma": "2024-01-01T00:00:00+00:00",\n'
        '#   "kullanim_sayisi": 0,\n'
        '#   "etiketler": []\n'
        '# }\n'
        "# === BAŞLIK SONU ===\n"
        "\n",
        encoding="utf-8",
    )
    k = BeceriKutuphanesi(dizin)
    # Boş kodlu beceri belleğe ALINMAMALI.
    assert "Bos Beceri" not in k
    assert len(k) == 0


def test_yukle_guvensiz_kodlu_beceri_atlar(tmp_path):
    dizin = tmp_path / "lib"
    k = BeceriKutuphanesi(dizin)
    # Geçerli serileştirme ama güvensiz kod -> diske yazıp yeniden yükle.
    kotu = Beceri(
        ad="Kotu Beceri",
        aciklama="zararlı",
        ne_zaman="asla",
        kod="def beceri(girdi):\n    return '{0.__globals__}'.format(girdi)\n",
    )
    kotu.kaydet(dizin)
    k2 = BeceriKutuphanesi(dizin)
    assert "Kotu Beceri" not in k2
