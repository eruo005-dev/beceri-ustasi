"""KumHavuzu / Sandbox executor — runs every skill in a child process.

Bir beceri ASLA ana süreçte ``exec``/``eval`` edilmez. Bunun yerine geçici,
hapsedilmiş (jailed) bir çalışma dizinine yazılır ve ``python3`` alt-süreci
olarak çalıştırılır. Girdi JSON olarak verilir; sonuç stdout'tan JSON olarak
okunur. Zaman aşımı, asgari ortam değişkenleri ve çalışma dizini hapsi uygulanır.

Even though :func:`beceri_ustasi.dogrulayici.guvenli_mi` is the first gate, the
sandbox is a defense-in-depth layer: validation runs again *inside* the child,
the working directory is a throwaway temp dir, and a hard timeout bounds runtime.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from .dogrulayici import guvenli_mi

# OS-düzeyi izolasyon aracı (Linux'ta ``bubblewrap``). Bu, becerinin yürütülmesi
# için GERÇEK güvenlik sınırıdır; AST doğrulayıcı + kısıtlı ad alanı yalnızca
# en iyi çaba sertleştirmedir. ``bwrap`` yoksa ve kullanıcı açıkça onay
# vermediyse araç KAPALI-DURUMDA (fail-closed) kalır ve hiçbir kod çalıştırmaz.
_BWRAP = shutil.which("bwrap")


@dataclass
class CalismaSonucu:
    """Sandbox çalıştırma sonucu / structured sandbox result."""

    basarili: bool
    sonuc: Any = None
    # "dogrulama" | "izolasyon_yok" | "zaman_asimi" | "cokme" | "protokol"
    # | "boyut_asildi"
    hata_turu: Optional[str] = None
    hata: str = ""

    def __bool__(self) -> bool:  # pragma: no cover - kolaylık
        return self.basarili


# Alt-süreç koşucusu (runner). KRİTİK GÜVENLİK TASARIMI:
# Beceri kodu, koşucunun modül ad alanında DEĞİL; ``os``/``sys``/``subprocess``
# gibi adların BULUNMADIĞI, kısıtlı bir ad alanında (``_g``) ``exec`` edilir.
# Böylece AST doğrulayıcı bir şekilde atlatılsa bile, beceri kodu çalışma anında
# tehlikeli modüllere erişemez (savunma derinliği). İçe aktarma, yalnızca izinli
# modüllere izin veren özel bir ``__import__`` ile sınırlandırılır; yerleşikler
# (builtins) güvenli bir alt küme ile değiştirilir (``open``/``eval``/``exec``/
# ``getattr`` vb. yoktur). Tek dosya yardımcısı ``acik_dosya`` hapsedilmiştir.
_GUVENLI_PREAMBLE = r'''
import json as _json, sys as _sys, os as _os, builtins as _b

_JAIL = _os.path.abspath(_os.getcwd())
_IZINLI_MOD = frozenset({"math", "json", "re", "string",
    "decimal", "itertools", "functools",
    "textwrap", "unicodedata", "heapq", "bisect"})
_gercek_import = _b.__import__

# Sertleştirme: çocuk süreçte ``os``/``subprocess`` vb.'yi sys.modules'tan da
# düşür. Böylece izin verilen bir modülün alt-modülü üzerinden
# ``...sys.modules['os']`` ile os'a ulaşma yolu da kapanır (gerçek sınır yine OS
# izolasyonudur; bu yalnızca guvensiz_ortam yolundaki saldırı yüzeyini daraltır).
for _kotu in ("os", "subprocess", "socket", "shutil", "posix", "nt",
              "_posixsubprocess", "pty", "ctypes"):
    _sys.modules.pop(_kotu, None)

def _guvenli_import(_ad, *_a, **_k):
    _kok = _ad.split(".")[0]
    if _kok not in _IZINLI_MOD:
        raise ImportError("Izin verilmeyen modul: " + repr(_ad))
    return _gercek_import(_ad, *_a, **_k)

def acik_dosya(ad, kip="r", *a, **k):
    """Yalnızca hapsedilmiş çalışma dizini içinde dosya açar."""
    hedef = _os.path.abspath(_os.path.join(_JAIL, ad))
    if _os.path.commonpath([_JAIL, hedef]) != _JAIL:
        raise PermissionError("Calisma dizini disina erisim engellendi: " + repr(ad))
    return open(hedef, kip, *a, **k)

_GUVENLI_ADLAR = ("abs", "all", "any", "ascii", "bin", "bool", "bytearray",
    "bytes", "callable", "chr", "complex", "dict", "divmod", "enumerate",
    "filter", "float", "format", "frozenset", "hash", "hex", "int", "isinstance",
    "issubclass", "iter", "len", "list", "map", "max", "min", "next", "oct",
    "ord", "pow", "print", "range", "repr", "reversed", "round", "set", "slice",
    "sorted", "str", "sum", "tuple", "zip", "__build_class__", "BaseException",
    "Exception", "ArithmeticError", "AssertionError", "AttributeError",
    "ImportError", "IndexError", "KeyError", "LookupError", "NameError",
    "NotImplementedError", "OverflowError", "RecursionError", "RuntimeError",
    "StopIteration", "TypeError", "UnicodeError", "ValueError", "ZeroDivisionError")
_safe_builtins = {}
for _ad in _GUVENLI_ADLAR:
    if hasattr(_b, _ad):
        _safe_builtins[_ad] = getattr(_b, _ad)
_safe_builtins["__import__"] = _guvenli_import
_safe_builtins["True"] = True
_safe_builtins["False"] = False
_safe_builtins["None"] = None

# Beceri kodu, KISITLI ad alanında çalıştırılır (os/sys/builtins burada YOK).
_g = {"__builtins__": _safe_builtins, "acik_dosya": acik_dosya, "__name__": "beceri"}
exec({KOD_REPR}, _g)
'''

# Çalıştırma koşucusu: kısıtlı ad alanındaki ``beceri(girdi)`` çağrılır.
_KOSUCU_SABLONU = _GUVENLI_PREAMBLE + r'''
def _main():
    _girdi = _json.loads(_sys.stdin.read() or "{}")
    _sonuc = _g["beceri"](_girdi)
    _govde = _json.dumps(_sonuc, ensure_ascii=False, default=str)
    # Devasa sonucu boruya (pipe) yazmadan ÖNCE boyutu sınırla (DoS koruması).
    if len(_govde.encode("utf-8")) > {AZAMI_BOYUT}:
        _sys.stderr.write("beceri-ustasi: sonuc boyutu sinirini asti")
        _sys.exit(7)
    _sys.stdout.write("\x1e" + _govde)
    _sys.stdout.flush()

if __name__ == "__main__":
    _main()
'''

# Öz-test koşucusu: kısıtlı ad alanındaki ``test()`` çağrılır. ``test`` gerçek
# ``beceri`` fonksiyonunu çağırabilir (her ikisi de ``_g`` içinde tanımlıdır).
_TEST_KOSUCU_SABLONU = _GUVENLI_PREAMBLE + r'''
def _main():
    _g["test"]()
    _sys.stdout.write("\x1e" + _json.dumps(True))
    _sys.stdout.flush()

if __name__ == "__main__":
    _main()
'''

# Sonucu, becerinin yazdırabileceği gürültüden ayırmak için bir işaretçi.
_AYIRAC = "\x1e"

# Bir beceri sonucunun azami kodlanmış (UTF-8) boyutu. Kötü niyetli ya da hatalı
# bir beceri ``{str(i): i for i in range(500000)}`` gibi yüzlerce MB'lık bir sonuç
# döndürerek hem alt-süreçte hem de istemcide JSON çözümlemesiyle bellek tüketip
# çökme (DoS) yaratabilir. Bu sınır, sonucu çözümlemeden ÖNCE uygulanır.
_VARSAYILAN_AZAMI_SONUC_BOYUTU = 10 * 1024 * 1024  # 10 MiB


class KumHavuzu:
    """Beceri kodunu alt-süreçte güvenle çalıştıran kum havuzu."""

    def __init__(
        self,
        zaman_asimi: float = 5.0,
        azami_sonuc_boyutu: int = _VARSAYILAN_AZAMI_SONUC_BOYUTU,
        guvensiz_ortam: bool = False,
    ) -> None:
        self.zaman_asimi = zaman_asimi
        # Sonuç (JSON) için azami kodlanmış bayt boyutu; DoS'a karşı koruma.
        self.azami_sonuc_boyutu = azami_sonuc_boyutu
        # KAPALI-DURUM (fail-closed) geçişi: OS-düzeyi izolasyon (bwrap) yoksa,
        # üretilen kod YALNIZCA ``guvensiz_ortam=True`` ile çalıştırılır. Bu
        # bayrak SADECE tek kullanımlık / izole bir ortamda (konteyner/VM)
        # verilmelidir. Varsayılan False → izolasyon yoksa hiçbir kod çalışmaz.
        self.guvensiz_ortam = guvensiz_ortam

    def calistir(self, kod: str, girdi: dict) -> CalismaSonucu:
        """Bir beceriyi (``beceri(girdi)``) kum havuzunda çalıştırır."""
        return self._kos(kod, girdi, _KOSUCU_SABLONU)

    def oz_test(self, kod: str) -> CalismaSonucu:
        """Beceri + ``test()`` öz-testini kum havuzunda çalıştırır.

        Beceri kodu değiştirilmez; bu yüzden ``test()`` gerçek ``beceri``
        fonksiyonunu çağırabilir (özyineleme yok). Başarılıysa ``sonuc=True``.
        """
        return self._kos(kod, {}, _TEST_KOSUCU_SABLONU)

    def _kos(self, kod: str, girdi: dict, sablon: str) -> CalismaSonucu:
        # 1) Her zaman önce AST doğrulaması (en iyi çaba sertleştirme).
        guvenli, sebep = guvenli_mi(kod)
        if not guvenli:
            return CalismaSonucu(False, hata_turu="dogrulama", hata=sebep)

        # 1.5) KAPALI-DURUM (fail-closed) KAPISI — GERÇEK güvenlik sınırı.
        # AST doğrulayıcı + kısıtlı ad alanı bir güvenlik sınırı DEĞİLDİR
        # (izin verilen modüller ``random._os`` gibi os/sys'i yeniden dışa
        # aktarabilir). Bu yüzden, OS-düzeyi izolasyon (bwrap) yoksa ve
        # kullanıcı açıkça ``guvensiz_ortam=True`` ile onay vermediyse, hiçbir
        # kod ÇALIŞTIRILMAZ.
        if _BWRAP is None and not self.guvensiz_ortam:
            return CalismaSonucu(
                False,
                hata_turu="izolasyon_yok",
                hata=(
                    "Bu araç üretilen kodu çalıştırmadan önce OS-düzeyi izolasyon "
                    "ister; Linux'ta `bubblewrap` (bwrap) kurun (otomatik ağsız "
                    "kum havuzu), bir konteyner/VM içinde çalıştırın, ya da "
                    "YALNIZCA tek kullanımlık/izole bir ortamda `guvensiz_ortam="
                    "True` geçin. / This tool requires OS-level isolation before "
                    "running generated code; install bubblewrap (bwrap) on Linux, "
                    "run in a container/VM, or pass guvensiz_ortam=True ONLY in a "
                    "disposable/isolated environment."
                ),
            )

        kosucu = sablon.replace("{AZAMI_BOYUT}", str(self.azami_sonuc_boyutu))
        # Beceri kaynağı, koşucunun ad alanına gömülmek yerine bir dize sabiti
        # olarak (repr) embed edilir ve kısıtlı ``_g`` içinde ``exec`` edilir.
        kosucu = kosucu.replace("{KOD_REPR}", repr(kod))

        # 2) Hapsedilmiş geçici çalışma dizini.
        with tempfile.TemporaryDirectory(prefix="beceri_kum_") as jail:
            kosucu_yolu = Path(jail) / "_kosucu.py"
            kosucu_yolu.write_text(kosucu, encoding="utf-8")

            # 3) Asgari ortam — PATH dışında neredeyse hiçbir şey yok.
            ortam = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONHASHSEED": "0",
                # Becerinin proje paketlerini içe aktarmasını önlemek için
                # PYTHONPATH'i kasıtlı olarak boş bırakıyoruz.
                "PYTHONPATH": "",
            }

            # 4) Komutu oluştur. ``bwrap`` mevcutsa, alt-süreci GERÇEK bir kum
            # havuzunda çalıştır: tüm namespace'ler ayrılır, ağ yok, jail
            # dışında yazılabilir bağlama yok. ``bwrap`` yoksa (ör. macOS),
            # buraya yalnızca ``guvensiz_ortam=True`` ile gelinir; bu durumda
            # OS izolasyonu OLMADAN çalışılır (yalnızca izole ortam içindir).
            ic_komut = [sys.executable, "-I", "-S", str(kosucu_yolu)]
            if _BWRAP is not None:
                komut = [
                    _BWRAP,
                    "--unshare-all",
                    "--net-none",
                    "--die-with-parent",
                    "--new-session",
                    "--ro-bind", "/", "/",
                    "--tmpfs", "/tmp",
                    "--bind", jail, jail,
                    "--chdir", jail,
                    "--",
                ] + ic_komut
            else:
                komut = ic_komut

            try:
                surec = subprocess.run(
                    komut,
                    input=json.dumps(girdi, ensure_ascii=False),
                    capture_output=True,
                    text=True,
                    timeout=self.zaman_asimi,
                    cwd=jail,
                    env=ortam,
                )
            except subprocess.TimeoutExpired:
                return CalismaSonucu(
                    False,
                    hata_turu="zaman_asimi",
                    hata=f"Beceri {self.zaman_asimi} sn içinde tamamlanmadı.",
                )

            if surec.returncode == 7:
                # Alt-süreç, sonucu yazmadan önce boyut sınırını aştığını
                # bildirdi (DoS koruması).
                return CalismaSonucu(
                    False,
                    hata_turu="boyut_asildi",
                    hata=(
                        "Beceri sonucu boyut sınırını aştı "
                        f"({self.azami_sonuc_boyutu} bayt)."
                    ),
                )

            if surec.returncode != 0:
                ayrinti = (surec.stderr or "").strip().splitlines()
                son = ayrinti[-1] if ayrinti else "Bilinmeyen hata."
                return CalismaSonucu(
                    False,
                    hata_turu="cokme",
                    hata=f"Alt-süreç çöktü (kod {surec.returncode}): {son}",
                )

            cikti = surec.stdout
            if _AYIRAC not in cikti:
                return CalismaSonucu(
                    False,
                    hata_turu="protokol",
                    hata="Beceri geçerli bir JSON sonucu döndürmedi.",
                )

            ham = cikti.rsplit(_AYIRAC, 1)[1].strip()

            # Sonucu çözümlemeden ÖNCE boyut sınırını uygula: devasa bir çıktıyı
            # ``json.loads`` ile çözümlemek belleği şişirip istemciyi çökertebilir.
            ham_boyut = len(ham.encode("utf-8"))
            if ham_boyut > self.azami_sonuc_boyutu:
                return CalismaSonucu(
                    False,
                    hata_turu="boyut_asildi",
                    hata=(
                        "Beceri sonucu boyut sınırını aştı "
                        f"({ham_boyut} > {self.azami_sonuc_boyutu} bayt)."
                    ),
                )

            try:
                sonuc = json.loads(ham)
            except json.JSONDecodeError as hata:
                return CalismaSonucu(
                    False,
                    hata_turu="protokol",
                    hata=f"Sonuç JSON olarak çözümlenemedi: {hata}",
                )

            return CalismaSonucu(True, sonuc=sonuc)
