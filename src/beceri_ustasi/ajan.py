"""UstaAjan / the master agent.

Akış:
1. Görev gelir → ``kutuphane.bul`` ile uygun beceri aranır.
2. Eşleşme varsa → kum havuzunda çalıştırılır, sonuç döndürülür (kullanım sayacı
   artar). Yeniden üretim yapılmaz.
3. Eşleşme yoksa → ``BeceriUretici`` ile yeni beceri oluşturulur (doğrula → test
   → onay → kur) ve hemen çalıştırılır.

Deneme sayısı sınırlıdır (sonsuz üretim döngüsü olmaz).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from .beceri import Beceri
from .calistirici import CalismaSonucu, KumHavuzu
from .kutuphane import BeceriKutuphanesi
from .uretici import BeceriUretici


@dataclass
class AjanSonucu:
    """Ajanın bir göreve verdiği yanıt."""

    basarili: bool
    sonuc: Any = None
    beceri_adi: Optional[str] = None
    yeni_mi_uretildi: bool = False
    mesaj: str = ""


class UstaAjan:
    def __init__(
        self,
        llm,
        kutuphane: BeceriKutuphanesi,
        kum_havuzu: Optional[KumHavuzu] = None,
        onay_geri_cagrisi: Optional[Callable[[Beceri], bool]] = None,
        otomatik: bool = False,
        guvensiz_ortam: bool = False,
    ) -> None:
        self.llm = llm
        self.kutuphane = kutuphane
        # guvensiz_ortam: OS izolasyonu (bwrap) yoksa, üretilen kodu YALNIZCA
        # izole/tek kullanımlık bir ortamda çalıştırmaya izin verir.
        self.kum_havuzu = kum_havuzu or KumHavuzu(guvensiz_ortam=guvensiz_ortam)
        self.otomatik = otomatik
        self.uretici = BeceriUretici(
            llm=llm,
            kutuphane=kutuphane,
            kum_havuzu=self.kum_havuzu,
            onay_geri_cagrisi=onay_geri_cagrisi,
        )

    def _calistir(self, beceri: Beceri, girdi: dict) -> CalismaSonucu:
        sonuc = self.kum_havuzu.calistir(beceri.kod, girdi)
        if sonuc.basarili:
            beceri.kullanim_sayisi += 1
            self.kutuphane.ekle(beceri)  # sayacı diske yaz
        return sonuc

    def coz(self, gorev: str, girdi: Optional[dict] = None, azami_deneme: int = 1) -> AjanSonucu:
        """Bir görevi çöz: var olan beceriyi kullan ya da yenisini üret."""
        girdi = girdi or {}

        # 1) Var olan beceriyi ara.
        mevcut = self.kutuphane.bul(gorev)
        if mevcut is not None:
            sonuc = self._calistir(mevcut, girdi)
            if sonuc.basarili:
                return AjanSonucu(
                    True,
                    sonuc=sonuc.sonuc,
                    beceri_adi=mevcut.ad,
                    yeni_mi_uretildi=False,
                    mesaj=f"Mevcut beceri kullanıldı: {mevcut.ad}",
                )
            # Mevcut beceri çalışmadıysa yeni üretmeyi dene.

        # 2) Yeni beceri üret (denemelerle sınırlı).
        son_sebep = "Bilinmeyen hata."
        for _ in range(max(1, azami_deneme)):
            uretim = self.uretici.uret(gorev, otomatik=self.otomatik)
            if not uretim.basarili:
                son_sebep = uretim.sebep
                continue
            beceri = uretim.beceri
            assert beceri is not None
            sonuc = self._calistir(beceri, girdi)
            if sonuc.basarili:
                return AjanSonucu(
                    True,
                    sonuc=sonuc.sonuc,
                    beceri_adi=beceri.ad,
                    yeni_mi_uretildi=True,
                    mesaj=f"Yeni beceri üretildi ve çalıştırıldı: {beceri.ad}",
                )
            son_sebep = f"Üretilen beceri çalıştırılamadı: {sonuc.hata}"

        return AjanSonucu(False, mesaj=son_sebep)
