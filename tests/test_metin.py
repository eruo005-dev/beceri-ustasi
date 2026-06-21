from __future__ import annotations

from beceri_ustasi.metin import benzerlik, belirteclestir, slug, turkce_kucult


def test_turkce_kucult_dotlu_i():
    assert turkce_kucult("İSTANBUL") == "istanbul"
    assert turkce_kucult("IŞIK") == "ışık"
    assert turkce_kucult("ÇĞÖŞÜ") == "çğöşü"


def test_belirteclestir_durdurma_sozcukleri():
    bel = belirteclestir("metni ve şunu tersine çevir")
    assert "ve" not in bel
    # Belirteçler ASCII'ye katlanır: "şunu" -> "sunu" (Türkçe/ASCII tutarlılığı).
    assert "sunu" in bel
    assert "tersine" in bel


def test_belirteclestir_ascii_turkce_tutarli():
    # 'için' (Türkçe) ile 'icin' (ASCII) AYNI belirteç kümesine düşmeli; aksi
    # halde aynı anlamdaki aramalar yanlış-negatif sonuç verir.
    assert belirteclestir("soru için cevap") == belirteclestir("soru icin cevap")
    # Türkçe yazımdaki durdurma sözcüğü ('için') de elenmeli.
    assert belirteclestir("için") == set()


def test_benzerlik():
    assert benzerlik("metni tersine çevir", "metni ters çevir") > 0.3
    assert benzerlik("hava durumu", "matris çarpımı") == 0.0


def test_slug_ascii():
    assert slug("Metni Tersine Çevir") == "metni_tersine_cevir"
    assert slug("") == "beceri"


def test_slug_uzunluk_siniri():
    # Çok uzun bir 'ad', dosya sistemi sınırını (255 bayt) aşan bir slug
    # üretmemeli; aksi halde kaydetme 'OSError: File name too long' ile çöker.
    uzun = slug("a" * 500)
    assert len(uzun) <= 200
    # '.beceri.py' soneki eklendiğinde bile 255'in altında kalmalı.
    assert len(uzun) + len(".beceri.py") < 255


def test_slug_uzun_adlar_cakismaz():
    # Kırpma sonrası başı aynı olan farklı uzun ad'lar AYNI dosyaya
    # çakışmamalı (hash soneki ile çarpışma önleme).
    a = slug("a" * 300)
    b = slug("a" * 300 + "_farkli_son_ek")
    assert a != b
    assert len(a) <= 200 and len(b) <= 200
