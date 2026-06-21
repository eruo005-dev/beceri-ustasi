"""Beceri (Skill) veri modeli ve serileştirme.

A skill is a small Python module that defines ``def beceri(girdi: dict) -> Any``.
It is stored on disk as a ``.beceri.py`` file: a machine-readable header in a
module docstring (JSON) followed by the skill source code.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .metin import slug

# Üst-veri (metadata) bloğunu işaretleyen sınırlayıcılar.
_BASLIK_BAS = "# === BECERI-USTASI BAŞLIK ==="
_BASLIK_SON = "# === BAŞLIK SONU ==="


def _simdi() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Beceri:
    """Tek bir beceri / a single self-contained skill."""

    ad: str
    aciklama: str
    ne_zaman: str
    kod: str
    test_kodu: Optional[str] = None
    olusturulma: str = field(default_factory=_simdi)
    kullanim_sayisi: int = 0
    etiketler: list = field(default_factory=list)

    # --- serileştirme -----------------------------------------------------

    def basliga_cevir(self) -> dict:
        """Üst-veriyi (kod hariç) sözlüğe çevirir."""
        d = asdict(self)
        d.pop("kod", None)
        d.pop("test_kodu", None)
        return d

    def metne_cevir(self) -> str:
        """Beceriyi tek bir ``.beceri.py`` dosya metnine serileştirir."""
        baslik = json.dumps(self.basliga_cevir(), ensure_ascii=False, indent=2)
        parcalar = [_BASLIK_BAS]
        for satir in baslik.splitlines():
            parcalar.append("# " + satir)
        parcalar.append(_BASLIK_SON)
        parcalar.append("")
        parcalar.append(self.kod.rstrip())
        parcalar.append("")
        if self.test_kodu:
            parcalar.append("# === TEST ===")
            parcalar.append(self.test_kodu.rstrip())
            parcalar.append("")
        return "\n".join(parcalar)

    @classmethod
    def metinden(cls, metin: str) -> "Beceri":
        """``metne_cevir`` çıktısını tekrar bir ``Beceri`` nesnesine ayrıştırır."""
        satirlar = metin.splitlines()
        baslik_satirlari: list = []
        toplaniyor = False
        govde_basi = 0
        for i, satir in enumerate(satirlar):
            if satir.strip() == _BASLIK_BAS:
                toplaniyor = True
                continue
            if satir.strip() == _BASLIK_SON:
                toplaniyor = False
                govde_basi = i + 1
                break
            if toplaniyor:
                baslik_satirlari.append(satir.lstrip("# ").rstrip() if satir.startswith("#") else satir)

        if not baslik_satirlari:
            raise ValueError("Geçerli bir beceri başlığı bulunamadı.")

        baslik = json.loads("\n".join(baslik_satirlari))

        govde = "\n".join(satirlar[govde_basi:])
        kod, _, kalan = govde.partition("# === TEST ===")
        test_kodu = kalan.strip() or None

        return cls(
            ad=baslik["ad"],
            aciklama=baslik["aciklama"],
            ne_zaman=baslik.get("ne_zaman", ""),
            kod=kod.strip(),
            test_kodu=test_kodu,
            olusturulma=baslik.get("olusturulma", _simdi()),
            kullanim_sayisi=int(baslik.get("kullanim_sayisi", 0)),
            etiketler=list(baslik.get("etiketler", [])),
        )

    # --- yardımcılar ------------------------------------------------------

    def dosya_adi(self) -> str:
        return slug(self.ad) + ".beceri.py"

    def kaydet(self, dizin) -> Path:
        dizin = Path(dizin)
        dizin.mkdir(parents=True, exist_ok=True)
        yol = dizin / self.dosya_adi()
        yol.write_text(self.metne_cevir(), encoding="utf-8")
        return yol

    @classmethod
    def yukle(cls, yol) -> "Beceri":
        yol = Path(yol)
        return cls.metinden(yol.read_text(encoding="utf-8"))
