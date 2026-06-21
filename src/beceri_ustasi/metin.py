"""Türkçe metin yardımcıları / Turkish text helpers.

Turkish has dotted/dotless i ("İ"/"i", "I"/"ı"). The default ``str.lower`` in
Python is locale-independent and gets these wrong (e.g. ``"İ".lower()`` ->
``"i̇"`` with a combining dot). These helpers do the linguistically correct
thing without any external dependency.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

# Dosya adı slug'ının azami uzunluğu. Çoğu dosya sisteminde tek bir ad bileşeni
# 255 bayt ile sınırlıdır; ``.beceri.py`` soneki ve dizin ayıracı için tampon
# bırakacak şekilde 200'de kırpıyoruz. Aksi halde çok uzun ``ad`` değerleri
# ``OSError: File name too long`` (errno 63/36) ile çöker.
_AZAMI_SLUG_UZUNLUGU = 200

# Explicit Turkish case mappings for the tricky letters.
_KUCUK = {
    "I": "ı",
    "İ": "i",
    "Ş": "ş",
    "Ç": "ç",
    "Ğ": "ğ",
    "Ü": "ü",
    "Ö": "ö",
}

_KELIME_DESENI = re.compile(r"[0-9a-zçğıöşü]+", re.IGNORECASE)

# Aksanlı Türkçe harfleri ASCII karşılıklarına indirir. Arama/eşleşme sırasında
# "için" ile "icin" gibi yazımların AYNI belirtece düşmesini sağlar; aksi halde
# Türkçe ve ASCII yazımlar farklı belirteç kümeleri üretip yanlış-negatif arama
# sonuçları doğurur (örn. 'soru icin cevap' ile 'soru için cevap' eşleşmez).
_ASCII_KATLAMA = str.maketrans("çğıöşü", "cgiosu")


def asciye_katla(belirtec: str) -> str:
    """Bir belirteci aksansız ASCII biçimine indirir ('için' -> 'icin')."""
    return belirtec.translate(_ASCII_KATLAMA)


def turkce_kucult(metin: str) -> str:
    """Türkçe kurallarına uygun küçük harfe çevirir."""
    cikti = []
    for ch in metin:
        if ch in _KUCUK:
            cikti.append(_KUCUK[ch])
        else:
            cikti.append(ch.lower())
    return "".join(cikti)


# Çok sık geçen, ayırt edici olmayan Türkçe sözcükler (stop words).
DURDURMA_SOZCUKLERI = frozenset(
    {
        "ve",
        "ile",
        "bir",
        "bu",
        "şu",
        "o",
        "için",
        "gibi",
        "ama",
        "veya",
        "de",
        "da",
        "ki",
        "mi",
        "the",
        "a",
        "an",
        "to",
        "of",
        "and",
        "or",
    }
)


# Durdurma sözcüklerini de ASCII-katlanmış biçimde karşılaştırırız ki "için"
# ve "icin" gibi yazımların ikisi de durdurma sözcüğü olarak elensin (tutarlılık).
_DURDURMA_KATLANMIS = frozenset(asciye_katla(s) for s in DURDURMA_SOZCUKLERI)


def belirteclestir(metin: str, durdurma: bool = True) -> set:
    """Metni küçük harfli belirteç (token) kümesine ayırır.

    Türkçe küçültme uygular ve aksanlı harfleri ASCII'ye katlar; böylece "için"
    ile "icin" gibi yazımlar AYNI belirtece düşer ve arama tutarlı olur. İsteğe
    bağlı olarak durdurma sözcüklerini eler.
    """
    kucuk = turkce_kucult(metin)
    belirtecler = {asciye_katla(b) for b in _KELIME_DESENI.findall(kucuk)}
    if durdurma:
        belirtecler = {b for b in belirtecler if b not in _DURDURMA_KATLANMIS}
    return belirtecler


def benzerlik(a: str, b: str) -> float:
    """İki metin arasında Jaccard belirteç benzerliği (0..1)."""
    ta = belirteclestir(a)
    tb = belirteclestir(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    kesisim = ta & tb
    birlesim = ta | tb
    return len(kesisim) / len(birlesim)


def slug(metin: str) -> str:
    """Dosya adı için güvenli, ASCII slug üretir."""
    kucuk = turkce_kucult(metin)
    # Türkçe karakterleri ASCII'ye indir.
    cevrim = str.maketrans("çğıöşü", "cgiosu")
    kucuk = kucuk.translate(cevrim)
    kucuk = unicodedata.normalize("NFKD", kucuk).encode("ascii", "ignore").decode("ascii")
    kucuk = re.sub(r"[^a-z0-9]+", "_", kucuk).strip("_")
    kucuk = kucuk or "beceri"
    # Dosya sistemi ad sınırını (genellikle 255 bayt) aşmamak için kırp. Uzun
    # ad'larda kısa bir hash soneki ekleriz; böylece kırpma sonrası başı aynı
    # olan farklı ad'lar tek bir dosyaya çakışmaz (çarpışma önleme).
    if len(kucuk) > _AZAMI_SLUG_UZUNLUGU:
        ozet = hashlib.sha1(metin.encode("utf-8")).hexdigest()[:8]
        # 8 karakter hash + '_' ayıracı için yer aç.
        bas = kucuk[: _AZAMI_SLUG_UZUNLUGU - 9].strip("_")
        kucuk = f"{bas}_{ozet}"
    return kucuk
