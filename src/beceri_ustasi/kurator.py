"""Kurator / library curator.

Beceri kütüphanesinin bakımını yapar:

* **Yinelenenleri bul** — açıklama benzerliğine göre yakın-kopya becerileri
  saptar (çevrimdışı, deterministik).
* **Buda (prune)** — bozuk (kum havuzunda öz-testi geçemeyen) veya hiç
  kullanılmamış becerileri ayıklar.
* **İyileştir/birleştir** — (isteğe bağlı, LLM ile) önerilerde bulunur.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .beceri import Beceri
from .calistirici import KumHavuzu
from .kutuphane import BeceriKutuphanesi
from .metin import benzerlik
from .uretici import BeceriUretici


@dataclass
class KuratorRaporu:
    """Kurator inceleme raporu."""

    yinelenen_ciftler: List[Tuple[str, str, float]] = field(default_factory=list)
    kaldirilan_yinelenenler: List[str] = field(default_factory=list)
    bozuk_beceriler: List[str] = field(default_factory=list)
    kullanilmayanlar: List[str] = field(default_factory=list)
    kaldirilanlar: List[str] = field(default_factory=list)


class Kurator:
    def __init__(
        self,
        kutuphane: BeceriKutuphanesi,
        kum_havuzu: Optional[KumHavuzu] = None,
        benzerlik_esigi: float = 0.6,
        guvensiz_ortam: bool = False,
    ) -> None:
        self.kutuphane = kutuphane
        # guvensiz_ortam: bozuk-tespiti öz-testi kum havuzunda çalıştırır; OS
        # izolasyonu (bwrap) yoksa bu yalnızca izole/tek kullanımlık ortamda
        # ``guvensiz_ortam=True`` ile mümkündür.
        self.kum_havuzu = kum_havuzu or KumHavuzu(guvensiz_ortam=guvensiz_ortam)
        self.benzerlik_esigi = benzerlik_esigi

    # --- yinelenen bulma -------------------------------------------------

    def yinelenenleri_bul(self) -> List[Tuple[str, str, float]]:
        """Eşik üstü benzerliğe sahip beceri çiftlerini döndürür."""
        beceriler = self.kutuphane.listele()
        ciftler: List[Tuple[str, str, float]] = []
        for i in range(len(beceriler)):
            for j in range(i + 1, len(beceriler)):
                a, b = beceriler[i], beceriler[j]
                metin_a = f"{a.aciklama} {a.ne_zaman}"
                metin_b = f"{b.aciklama} {b.ne_zaman}"
                puan = benzerlik(metin_a, metin_b)
                if puan >= self.benzerlik_esigi:
                    ciftler.append((a.ad, b.ad, round(puan, 3)))
        return ciftler

    @staticmethod
    def _hangisi_kalsin(a: Beceri, b: Beceri) -> Tuple[Beceri, Beceri]:
        """İkiliden hangisinin tutulacağını seçer: daha çok kullanılan, eşitlikte
        daha eski olan kalır. (kalan, kaldirilan) döner."""
        if a.kullanim_sayisi != b.kullanim_sayisi:
            return (a, b) if a.kullanim_sayisi > b.kullanim_sayisi else (b, a)
        # Eşit kullanım: daha eski olan (önce oluşturulan) kalır.
        return (a, b) if a.olusturulma <= b.olusturulma else (b, a)

    def yinelenenleri_temizle(self) -> List[str]:
        """Yakın-kopyaları deterministik olarak birleştirir; kaldırılan adları döner."""
        kaldirilanlar: List[str] = []
        # Sabit noktaya kadar yinele: her turda en az bir kopya kaldırılırsa devam.
        while True:
            ciftler = self.yinelenenleri_bul()
            if not ciftler:
                break
            ad_a, ad_b, _ = ciftler[0]
            a = self.kutuphane.get(ad_a)
            b = self.kutuphane.get(ad_b)
            if a is None or b is None:
                break
            _, kaldirilan = self._hangisi_kalsin(a, b)
            self.kutuphane.kaldir(kaldirilan.ad)
            kaldirilanlar.append(kaldirilan.ad)
        return kaldirilanlar

    # --- budama ----------------------------------------------------------

    def bozuklari_bul(self) -> List[str]:
        """Kendi öz-testini kum havuzunda geçemeyen becerileri saptar."""
        bozuk: List[str] = []
        for beceri in self.kutuphane.listele():
            uretici = BeceriUretici(llm=None, kutuphane=self.kutuphane, kum_havuzu=self.kum_havuzu)
            if not beceri.test_kodu:
                # Test yoksa en azından çağrılabilirliğini kontrol etmeyiz;
                # bozuk saymıyoruz.
                continue
            sarmal = uretici._oz_test_kodu(beceri)
            sonuc = self.kum_havuzu.oz_test(sarmal)
            # KAPALI-DURUM: OS izolasyonu yoksa öz-test ÇALIŞTIRILAMAZ. Bu durumda
            # beceriyi "bozuk" sayıp silmek YANLIŞ olur (doğrulanamayan ≠ bozuk).
            # Yalnızca testin gerçekten yürütülüp başarısız olduğu durumda bozuk say.
            if sonuc.hata_turu == "izolasyon_yok":
                continue
            if not sonuc.basarili:
                bozuk.append(beceri.ad)
        return bozuk

    def kullanilmayanlari_bul(self) -> List[str]:
        return [b.ad for b in self.kutuphane.listele() if b.kullanim_sayisi == 0]

    def buda(self, bozuklari_kaldir: bool = True, kullanilmayanlari_kaldir: bool = False) -> List[str]:
        """Bozuk ve (istenirse) kullanılmamış becerileri kaldırır."""
        kaldirilanlar: List[str] = []
        if bozuklari_kaldir:
            for ad in self.bozuklari_bul():
                if self.kutuphane.kaldir(ad):
                    kaldirilanlar.append(ad)
        if kullanilmayanlari_kaldir:
            for ad in self.kullanilmayanlari_bul():
                if self.kutuphane.kaldir(ad):
                    kaldirilanlar.append(ad)
        return kaldirilanlar

    # --- tam inceleme ----------------------------------------------------

    def incele(
        self,
        yinelenenleri_temizle: bool = True,
        bozuklari_kaldir: bool = True,
        kullanilmayanlari_kaldir: bool = False,
    ) -> KuratorRaporu:
        rapor = KuratorRaporu()
        rapor.yinelenen_ciftler = self.yinelenenleri_bul()
        rapor.bozuk_beceriler = self.bozuklari_bul()
        rapor.kullanilmayanlar = self.kullanilmayanlari_bul()

        if bozuklari_kaldir:
            for ad in list(rapor.bozuk_beceriler):
                if self.kutuphane.kaldir(ad):
                    rapor.kaldirilanlar.append(ad)
        if yinelenenleri_temizle:
            rapor.kaldirilan_yinelenenler = self.yinelenenleri_temizle()
            rapor.kaldirilanlar.extend(rapor.kaldirilan_yinelenenler)
        if kullanilmayanlari_kaldir:
            for ad in self.kullanilmayanlari_bul():
                if self.kutuphane.kaldir(ad):
                    rapor.kaldirilanlar.append(ad)
        return rapor

    # --- isteğe bağlı LLM iyileştirmesi ----------------------------------

    def iyilestir_oner(self, beceri: Beceri) -> Optional[str]:
        """LLM varsa, bir beceri için iyileştirme önerisi metni döndürür."""
        llm = getattr(self, "llm", None)
        if llm is None:
            return None
        return llm.uret(
            "Sen bir kod gözden geçiricisisin. Verilen Python becerisini sadelik "
            "ve doğruluk açısından kısaca değerlendir.",
            f"Beceri:\n{beceri.kod}",
        )
