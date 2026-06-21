"""BeceriKutuphanesi / directory-backed skill library.

Beceriler diskte ``.beceri.py`` dosyaları olarak saklanır. ``bul(gorev)``,
verilen göreve en uygun beceriyi Türkçe-doğru küçültme ve belirteç (token)
örtüşmesi ile bulur — ağır gömme (embedding) modeline gerek yoktur.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .beceri import Beceri
from .dogrulayici import guvenli_mi
from .metin import belirteclestir


class BeceriKutuphanesi:
    """Dizine dayalı beceri kütüphanesi."""

    def __init__(self, dizin) -> None:
        self.dizin = Path(dizin)
        self.dizin.mkdir(parents=True, exist_ok=True)
        self._beceriler: Dict[str, Beceri] = {}
        self.yukle()

    # --- temel işlemler ---------------------------------------------------

    def yukle(self) -> None:
        """Diskten tüm becerileri belleğe yükler.

        Her beceri yüklenirken kodu AST doğrulayıcıdan geçirilir; boş ya da
        güvensiz kod içeren dosyalar belleğe ALINMAZ. Aksi halde boş/bozuk
        kodlu beceriler yüklenir ve hatayı ancak çalıştırma anında verir
        (geç başarısızlık / veri bozulması). Atlanan dosyalar kayda geçer.
        """
        self._beceriler.clear()
        for yol in sorted(self.dizin.glob("*.beceri.py")):
            try:
                beceri = Beceri.yukle(yol)
            except Exception:
                # Bozuk dosyaları sessizce atla; Kurator bunları temizleyebilir.
                self._atlanan_kaydet(yol, "ayrıştırılamadı (parse hatası)")
                continue
            guvenli, sebep = guvenli_mi(beceri.kod)
            if not guvenli:
                # Boş kod, 'def beceri' eksikliği veya güvensiz kod -> reddet.
                self._atlanan_kaydet(yol, sebep)
                continue
            self._beceriler[beceri.ad] = beceri

    @staticmethod
    def _atlanan_kaydet(yol, sebep: str) -> None:
        """Yüklenirken atlanan dosyayı hata ayıklama için günlüğe yazar."""
        logging.getLogger(__name__).warning(
            "Beceri yüklenmedi (%s): %s", yol, sebep
        )

    def kaydet(self) -> None:
        """Bellekteki tüm becerileri diske yazar."""
        for beceri in self._beceriler.values():
            beceri.kaydet(self.dizin)

    def ekle(self, beceri: Beceri, kaydet: bool = True) -> None:
        self._beceriler[beceri.ad] = beceri
        if kaydet:
            beceri.kaydet(self.dizin)

    def kaldir(self, ad: str) -> bool:
        beceri = self._beceriler.pop(ad, None)
        if beceri is None:
            return False
        yol = self.dizin / beceri.dosya_adi()
        if yol.exists():
            yol.unlink()
        return True

    def listele(self) -> List[Beceri]:
        return list(self._beceriler.values())

    def get(self, ad: str) -> Optional[Beceri]:
        return self._beceriler.get(ad)

    def __len__(self) -> int:
        return len(self._beceriler)

    def __contains__(self, ad: str) -> bool:
        return ad in self._beceriler

    # --- arama ------------------------------------------------------------

    def _puan(
        self, gorev_belirtecleri: set, beceri: Beceri, durdurma: bool = True
    ) -> float:
        """Görev ile beceri arasında örtüşme puanı hesaplar.

        ``durdurma=False`` ise beceri havuzu da durdurma sözcüklerini korur;
        bu, görevin yalnızca durdurma sözcüklerinden oluştuğu yedek (fallback)
        aramada eşleşmenin mümkün olması için gereklidir.
        """
        if not gorev_belirtecleri:
            return 0.0
        # Beceri açıklaması + 'ne_zaman' + etiketler havuzu.
        havuz = belirteclestir(
            " ".join([beceri.aciklama, beceri.ne_zaman, " ".join(beceri.etiketler)]),
            durdurma=durdurma,
        )
        if not havuz:
            return 0.0
        kesisim = gorev_belirtecleri & havuz
        if not kesisim:
            return 0.0
        # Görev belirteçlerinin ne kadarı karşılandı (recall) + küçük bir
        # kesinlik (precision) terimi ile dengelenir.
        recall = len(kesisim) / len(gorev_belirtecleri)
        precision = len(kesisim) / len(havuz)
        return 0.75 * recall + 0.25 * precision

    def puanla(self, gorev: str) -> List[Tuple[Beceri, float]]:
        """Tüm becerileri göreve göre puanlayıp azalan sırada döndürür.

        Görev yalnızca durdurma sözcüklerinden oluşuyorsa (örn. 'için',
        've veya o') belirteç kümesi boşalır ve sessizce sonuçsuz kalırdı.
        Bunu önlemek için bu durumda durdurma sözcüklerini KORUYAN ikinci
        bir belirteçleme denenir; böylece eşleşme yine de mümkün olur.
        """
        durdurma = True
        belirtecler = belirteclestir(gorev)
        if not belirtecler:
            # Yalnızca durdurma sözcüklü görev: havuzu da durdurma sözcüklerini
            # KORUYARAK puanla, aksi halde kesişim her zaman boş kalır.
            durdurma = False
            belirtecler = belirteclestir(gorev, durdurma=False)
        puanli = [
            (b, self._puan(belirtecler, b, durdurma=durdurma))
            for b in self._beceriler.values()
        ]
        puanli.sort(key=lambda t: t[1], reverse=True)
        return puanli

    def bul(self, gorev: str, esik: float = 0.2) -> Optional[Beceri]:
        """Göreve en uygun beceriyi döndürür; eşik altındaysa ``None``."""
        puanli = self.puanla(gorev)
        if not puanli:
            return None
        beceri, puan = puanli[0]
        if puan < esik:
            return None
        return beceri
