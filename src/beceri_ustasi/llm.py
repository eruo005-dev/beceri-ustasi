"""LLM sağlayıcıları / provider-agnostic LLM clients.

``OpenAIUyumluLLM``  — OpenAI-uyumlu sohbet tamamlama uç noktası (httpx ile).
``SahteLLM``         — çevrimdışı, betikli sahte sağlayıcı; testler ve demo içindir.

Her ikisi de aynı arayüzü sunar: ``uret(sistem, kullanici) -> str``.
"""
from __future__ import annotations

import json
from typing import Callable, List, Optional, Union


class OpenAIUyumluLLM:
    """OpenAI-uyumlu (Chat Completions) bir uç noktayla konuşan istemci.

    OpenAI, Together, Groq, yerel ``llama.cpp``/Ollama köprüleri vb. ile çalışır.
    """

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        taban_url: str = "https://api.openai.com/v1",
        api_anahtari: Optional[str] = None,
        zaman_asimi: float = 60.0,
    ) -> None:
        self.model = model
        self.taban_url = taban_url.rstrip("/")
        self.api_anahtari = api_anahtari
        self.zaman_asimi = zaman_asimi

    def uret(self, sistem: str, kullanici: str) -> str:
        # httpx'i yalnızca gerçekten gerektiğinde içe aktar (çevrimdışı testler
        # bu yolu hiç kullanmaz).
        import httpx

        basliklar = {"Content-Type": "application/json"}
        if self.api_anahtari:
            basliklar["Authorization"] = f"Bearer {self.api_anahtari}"

        govde = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": kullanici},
            ],
            "temperature": 0.2,
        }

        with httpx.Client(timeout=self.zaman_asimi) as istemci:
            yanit = istemci.post(
                f"{self.taban_url}/chat/completions",
                headers=basliklar,
                json=govde,
            )
            yanit.raise_for_status()
            veri = yanit.json()
        return veri["choices"][0]["message"]["content"]


# SahteLLM'e verilebilecek bir betik öğesi: ya sabit metin ya da bir fonksiyon.
BetikOge = Union[str, Callable[[str, str], str]]


class SahteLLM:
    """Çevrimdışı, betikli sahte LLM.

    ``cevaplar`` listesindeki öğeler sırayla döndürülür; liste tükenirse son öğe
    tekrarlanır. Öğeler dize veya ``(sistem, kullanici) -> str`` fonksiyonu
    olabilir. Anahtar-sözcüğe göre eşleşen ``desenler`` de verilebilir.
    """

    def __init__(
        self,
        cevaplar: Optional[List[BetikOge]] = None,
        desenler: Optional[dict] = None,
    ) -> None:
        self.cevaplar: List[BetikOge] = list(cevaplar or [])
        self.desenler = desenler or {}
        self._indeks = 0
        self.cagri_kaydi: List[tuple] = []

    def uret(self, sistem: str, kullanici: str) -> str:
        self.cagri_kaydi.append((sistem, kullanici))

        # Önce desen eşleşmesi (kullanıcı isteminde anahtar sözcük).
        for anahtar, deger in self.desenler.items():
            if anahtar.lower() in kullanici.lower():
                return self._coz(deger, sistem, kullanici)

        if not self.cevaplar:
            return "{}"

        if self._indeks < len(self.cevaplar):
            oge = self.cevaplar[self._indeks]
            self._indeks += 1
        else:
            oge = self.cevaplar[-1]
        return self._coz(oge, sistem, kullanici)

    @staticmethod
    def _coz(oge: BetikOge, sistem: str, kullanici: str) -> str:
        if callable(oge):
            return oge(sistem, kullanici)
        return oge


def beceri_json(ad: str, aciklama: str, ne_zaman: str, kod: str, test_kodu: str = "") -> str:
    """Üreticinin beklediği JSON zarfını kolayca oluşturmak için yardımcı.

    Demo ve testlerde ``SahteLLM`` cevaplarını kurmak için kullanışlıdır.
    """
    return json.dumps(
        {
            "ad": ad,
            "aciklama": aciklama,
            "ne_zaman": ne_zaman,
            "kod": kod,
            "test_kodu": test_kodu,
        },
        ensure_ascii=False,
    )
