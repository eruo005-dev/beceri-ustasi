"""BeceriUretici / skill factory.

Bir görev verildiğinde LLM'den yeni bir beceri (fonksiyon + öz-test) yazmasını
ister; sonra sırayla:

1. **AST doğrulama** (``guvenli_mi``) — ilk ve zorunlu kapı.
2. **Kum havuzunda öz-test** — becerinin kendi testi alt-süreçte çalıştırılır.
3. **Onay** — varsayılan olarak insan onayı; ``--otomatik`` ile atlanabilir ama
   1 ve 2 HER ZAMAN çalışır.
4. **Kurulum** — kütüphaneye eklenir.

Doğrulamayı veya kendi testini geçemeyen beceriler reddedilir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable, Optional

from .beceri import Beceri
from .calistirici import KumHavuzu
from .dogrulayici import guvenli_mi
from .kutuphane import BeceriKutuphanesi

SISTEM_ISTEMI = (
    "Sen 'Beceri Ustası' adlı bir Türk yapay zeka ajanısın. Görevin, verilen bir "
    "işi çözen küçük, SAF (yan etkisiz) bir Python becerisi yazmaktır.\n"
    "KATI KURALLAR:\n"
    "1. Yalnızca tek bir JSON nesnesi döndür; başka metin yazma.\n"
    "2. JSON alanları: ad, aciklama, ne_zaman, kod, test_kodu.\n"
    "3. 'kod' alanı 'def beceri(girdi: dict):' fonksiyonunu tanımlamalı ve bir "
    "değer döndürmelidir (sonuç JSON-serileştirilebilir olmalı).\n"
    "4. 'test_kodu' alanı, 'def test():' tanımlamalı; beceriyi çağırıp 'assert' "
    "ile doğrulamalı, hata olursa istisna fırlatmalıdır.\n"
    "5. İçe aktarımlar yalnızca şu güvenli standart kütüphane alt kümesiyle "
    "sınırlı olmalı: math, json, re, string, statistics, decimal, itertools, "
    "functools, textwrap, unicodedata, heapq, bisect. os/sys/subprocess/socket/"
    "open vb. ve random/datetime/collections/fractions/typing YASAK.\n"
)


@dataclass
class UretimSonucu:
    """Üretim sonucu / structured factory result."""

    basarili: bool
    beceri: Optional[Beceri] = None
    sebep: str = ""
    asama: str = ""  # "ayristirma" | "dogrulama" | "test" | "onay" | "kuruldu"


def _json_cikar(metin: str) -> Optional[dict]:
    """LLM çıktısından ilk JSON nesnesini sağlamca ayıklar."""
    metin = metin.strip()
    # ```json ... ``` çitlerini temizle.
    cit = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", metin, re.DOTALL)
    if cit:
        metin = cit.group(1)
    # İlk '{' ile dengeli son '}' arasını bul.
    bas = metin.find("{")
    if bas == -1:
        return None
    derinlik = 0
    for i in range(bas, len(metin)):
        if metin[i] == "{":
            derinlik += 1
        elif metin[i] == "}":
            derinlik -= 1
            if derinlik == 0:
                try:
                    return json.loads(metin[bas : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


class BeceriUretici:
    """LLM destekli beceri fabrikası."""

    def __init__(
        self,
        llm,
        kutuphane: BeceriKutuphanesi,
        kum_havuzu: Optional[KumHavuzu] = None,
        onay_geri_cagrisi: Optional[Callable[[Beceri], bool]] = None,
        guvensiz_ortam: bool = False,
    ) -> None:
        self.llm = llm
        self.kutuphane = kutuphane
        # guvensiz_ortam: yalnızca izole/tek kullanımlık ortamda OS izolasyonu
        # olmadan çalıştırmaya izin verir; KumHavuzu'na iletilir.
        self.kum_havuzu = kum_havuzu or KumHavuzu(guvensiz_ortam=guvensiz_ortam)
        # Varsayılan: otomatik onay yok. Ajan/CLI bunu sağlar.
        self.onay_geri_cagrisi = onay_geri_cagrisi

    # --- öz-test --------------------------------------------------------

    def _oz_test_kodu(self, beceri: Beceri) -> str:
        """Beceri + kendi testini, kum havuzu öz-test koşucusuna verilecek tek
        bir kaynak halinde birleştirir.

        Beceri kodu DEĞİŞTİRİLMEZ; koşucu ``test()`` fonksiyonunu çağırır, böylece
        test gerçek ``beceri`` fonksiyonunu kullanır (özyineleme olmaz)."""
        return (
            beceri.kod.rstrip()
            + "\n\n"
            + (beceri.test_kodu or "def test():\n    return True").rstrip()
            + "\n"
        )

    # --- ana akış -------------------------------------------------------

    def uret(self, gorev: str, otomatik: bool = False) -> UretimSonucu:
        ham = self.llm.uret(SISTEM_ISTEMI, f"Görev: {gorev}")
        veri = _json_cikar(ham)
        if not veri or "kod" not in veri:
            return UretimSonucu(
                False, sebep="LLM geçerli bir beceri JSON'u döndürmedi.", asama="ayristirma"
            )

        beceri = Beceri(
            ad=veri.get("ad") or gorev[:60],
            aciklama=veri.get("aciklama", ""),
            ne_zaman=veri.get("ne_zaman", gorev),
            kod=veri["kod"],
            test_kodu=veri.get("test_kodu") or None,
            etiketler=list(veri.get("etiketler", [])),
        )

        # 1) AST doğrulaması — zorunlu, otomatik kipte bile.
        guvenli, sebep = guvenli_mi(beceri.kod)
        if not guvenli:
            return UretimSonucu(False, beceri=beceri, sebep=sebep, asama="dogrulama")

        # 2) Kum havuzunda öz-test.
        if beceri.test_kodu:
            test_sarmal = self._oz_test_kodu(beceri)
            t_guvenli, t_sebep = guvenli_mi(test_sarmal)
            if not t_guvenli:
                return UretimSonucu(
                    False, beceri=beceri, sebep=f"Test kodu güvensiz: {t_sebep}", asama="dogrulama"
                )
            sonuc = self.kum_havuzu.oz_test(test_sarmal)
            if not sonuc.basarili:
                return UretimSonucu(
                    False,
                    beceri=beceri,
                    sebep=f"Öz-test başarısız ({sonuc.hata_turu}): {sonuc.hata}",
                    asama="test",
                )

        # 3) Onay.
        if not otomatik:
            onay = self.onay_geri_cagrisi
            kabul = onay(beceri) if onay is not None else False
            if not kabul:
                return UretimSonucu(
                    False, beceri=beceri, sebep="Beceri kullanıcı tarafından onaylanmadı.", asama="onay"
                )

        # 4) Kurulum.
        self.kutuphane.ekle(beceri)
        return UretimSonucu(True, beceri=beceri, sebep="Beceri kuruldu.", asama="kuruldu")
