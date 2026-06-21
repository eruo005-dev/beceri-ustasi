"""Komut satırı arayüzü / CLI.

Kullanım:
    beceri-ustasi calistir "<gorev>" [--girdi '{"...": "..."}'] [--otomatik]
    beceri-ustasi beceriler
    beceri-ustasi kurator [--uygula]

Varsayılan LLM çevrimdışı çalışmaz; ortam değişkeni ``OPENAI_API_KEY`` (ve
isteğe bağlı ``OPENAI_BASE_URL`` / ``BECERI_MODEL``) ile gerçek bir sağlayıcı
kullanılır. Çevrimdışı tam tur için ``ornek.py`` betiğine bakın.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .ajan import UstaAjan
from .beceri import Beceri
from .kurator import Kurator
from .kutuphane import BeceriKutuphanesi
from .llm import OpenAIUyumluLLM


def _kutuphane_dizini(args) -> Path:
    if getattr(args, "dizin", None):
        return Path(args.dizin)
    return Path(os.environ.get("BECERI_DIZINI", Path.home() / ".beceri-ustasi" / "beceriler"))


def _llm_olustur():
    anahtar = os.environ.get("OPENAI_API_KEY")
    return OpenAIUyumluLLM(
        model=os.environ.get("BECERI_MODEL", "gpt-4o-mini"),
        taban_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        api_anahtari=anahtar,
    )


def _onay_iste(beceri: Beceri) -> bool:
    print("\n--- Yeni beceri önerisi / proposed new skill ---")
    print(f"Ad        : {beceri.ad}")
    print(f"Açıklama  : {beceri.aciklama}")
    print(f"Ne zaman  : {beceri.ne_zaman}")
    print("Kod:")
    print(beceri.kod)
    if beceri.test_kodu:
        print("Test:")
        print(beceri.test_kodu)
    yanit = input("\nBu beceriyi kurmak istiyor musunuz? [e/H] ").strip().lower()
    return yanit in ("e", "evet", "y", "yes")


def _komut_calistir(args) -> int:
    kutuphane = BeceriKutuphanesi(_kutuphane_dizini(args))
    girdi = json.loads(args.girdi) if args.girdi else {}
    if getattr(args, "guvensiz", False):
        print(
            "⚠️  --guvensiz: üretilen kod OS izolasyonu OLMADAN çalışacak; "
            "yalnızca tek kullanımlık/izole ortamda kullanın.",
            file=sys.stderr,
        )
    ajan = UstaAjan(
        llm=_llm_olustur(),
        kutuphane=kutuphane,
        onay_geri_cagrisi=_onay_iste,
        otomatik=args.otomatik,
        guvensiz_ortam=getattr(args, "guvensiz", False),
    )
    sonuc = ajan.coz(args.gorev, girdi=girdi)
    print(sonuc.mesaj)
    if sonuc.basarili:
        print("Sonuç:", json.dumps(sonuc.sonuc, ensure_ascii=False))
        return 0
    return 1


def _komut_beceriler(args) -> int:
    kutuphane = BeceriKutuphanesi(_kutuphane_dizini(args))
    beceriler = kutuphane.listele()
    if not beceriler:
        print("Kütüphanede henüz beceri yok.")
        return 0
    print(f"{len(beceriler)} beceri:")
    for b in beceriler:
        print(f"  • {b.ad}  (kullanım: {b.kullanim_sayisi})")
        print(f"    {b.aciklama}")
    return 0


def _komut_kurator(args) -> int:
    kutuphane = BeceriKutuphanesi(_kutuphane_dizini(args))
    if getattr(args, "guvensiz", False):
        print(
            "⚠️  --guvensiz: bozuk-tespiti öz-testleri OS izolasyonu OLMADAN "
            "çalışacak; yalnızca tek kullanımlık/izole ortamda kullanın.",
            file=sys.stderr,
        )
    kurator = Kurator(kutuphane, guvensiz_ortam=getattr(args, "guvensiz", False))
    if args.uygula:
        rapor = kurator.incele(
            yinelenenleri_temizle=True,
            bozuklari_kaldir=True,
            kullanilmayanlari_kaldir=args.kullanilmayanlari_kaldir,
        )
        print("Kaldırılan yinelenenler:", rapor.kaldirilan_yinelenenler or "yok")
        print("Bozuk (kaldırıldı):", rapor.bozuk_beceriler or "yok")
        print("Toplam kaldırılan:", rapor.kaldirilanlar or "yok")
    else:
        ciftler = kurator.yinelenenleri_bul()
        bozuk = kurator.bozuklari_bul()
        kullanilmayan = kurator.kullanilmayanlari_bul()
        print("Yinelenen çiftler:", ciftler or "yok")
        print("Bozuk beceriler  :", bozuk or "yok")
        print("Kullanılmayanlar :", kullanilmayan or "yok")
        print("\n(Uygulamak için: beceri-ustasi kurator --uygula)")
    return 0


def ana(argv=None) -> int:
    ayrac = argparse.ArgumentParser(
        prog="beceri-ustasi",
        description="Beceri Ustası — kendi becerilerini yazan Türkçe yapay zeka ajanı.",
    )
    ayrac.add_argument("--dizin", help="Beceri kütüphanesi dizini.")
    ayrac.add_argument(
        "--guvensiz",
        action="store_true",
        help=(
            "OS izolasyonu (bwrap) OLMADAN üretilen kodu çalıştır. "
            "YALNIZCA tek kullanımlık/izole bir ortamda (konteyner/VM) kullanın."
        ),
    )
    alt = ayrac.add_subparsers(dest="komut", required=True)

    p_cal = alt.add_parser("calistir", help="Bir görevi çöz (beceri bul ya da üret).")
    p_cal.add_argument("gorev", help="Çözülecek görev (Türkçe).")
    p_cal.add_argument("--girdi", help="Beceriye verilecek JSON girdi.")
    p_cal.add_argument("--otomatik", action="store_true", help="Onayı atla (AST + sandbox yine çalışır).")
    p_cal.set_defaults(func=_komut_calistir)

    p_bec = alt.add_parser("beceriler", help="Kurulu becerileri listele.")
    p_bec.set_defaults(func=_komut_beceriler)

    p_kur = alt.add_parser("kurator", help="Kütüphane bakımını incele/uygula.")
    p_kur.add_argument("--uygula", action="store_true", help="Önerileri uygula (kaldırma yapar).")
    p_kur.add_argument(
        "--kullanilmayanlari-kaldir",
        action="store_true",
        dest="kullanilmayanlari_kaldir",
        help="Hiç kullanılmamış becerileri de kaldır.",
    )
    p_kur.set_defaults(func=_komut_kurator)

    args = ayrac.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nİptal edildi.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(ana())
