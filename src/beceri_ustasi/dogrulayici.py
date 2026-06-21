"""AST doğrulayıcı / AST allowlist validator — the FIRST safety gate.

LLM tarafından üretilen kodu, çalıştırmadan ÖNCE statik olarak inceler. Tehlikeli
içe aktarmalar (import), tehlikeli yerleşik çağrılar, dunder erişimi vb. reddedilir.
Yalnızca güvenli, hesaplama-odaklı bir alt küme kabul edilir.

This never executes anything; it only parses the source into an AST and walks it.
"""
from __future__ import annotations

import ast
import re
from typing import Tuple

# İçe aktarımına izin verilen modüller (yalnızca saf hesaplama).
#
# UYARI / WARNING — BU İZİN LİSTESİ BİR GÜVENLİK SINIRI DEĞİLDİR.
# Bu allowlist yalnızca EN İYİ ÇABA (best-effort) bir SERTLEŞTİRME (hardening)
# katmanıdır; gerçek bir güvenlik sınırı DEĞİLDİR. İzin verilen "zararsız"
# modüller bile, dunder OLMAYAN öznitelikler üzerinden ``os``/``sys``'i yeniden
# dışa aktarabilir ve böylece bu doğrulayıcıyı atlatabilir. Kırmızı-takım
# tarafından doğrulanan SIZINTILAR: ``random._os`` gerçek ``os`` modülüdür
# (RCE), ``datetime``→sys, ``fractions``→sys, ``collections``→_sys,
# ``typing``→sys. Bu beş modül bu yüzden listeden ÇIKARILDI. Yine de, kalanların
# da benzer şekilde sızdırabileceği varsayılmalıdır: saf-Python AST izin listesi
# + kısıtlı ad alanı GÜVENİLİR BİR SINIR DEĞİLDİR.
#
# This allowlist is best-effort HARDENING, NOT a security boundary. Allowed
# modules can re-export os/sys via NON-dunder attributes (e.g. ``random._os``
# is the real os module → RCE). The REAL safety boundary is the OS-level
# sandbox in calistirici.py (fail-closed: bubblewrap or explicit opt-in).
IZINLI_MODULLER = frozenset(
    {
        "math",
        "json",
        "re",
        "string",
        # NOT: ``statistics`` çıkarıldı — ``statistics.random._os`` gerçek os'tur
        # (random'ı içe aktarır → aynı RCE yolu). / removed: re-exports os via random.
        "decimal",
        "itertools",
        "functools",
        "textwrap",
        "unicodedata",
        "heapq",
        "bisect",
    }
)

# Asla kullanılamayacak isimler (çağrı ya da ad olarak).
YASAKLI_ISIMLER = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "input",
        "breakpoint",
        "globals",
        "locals",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "memoryview",
        "exit",
        "quit",
        "help",
        # type() bir iç-gözlem (introspection) saldırı vektörüdür: type(x) ile
        # nesnenin sınıfına ulaşılıp __subclasses__/__bases__/__mro__ zincirine
        # geçilebilir; dir(type(x)) ise tüm dunder adlarını metin olarak sızdırır.
        "type",
        # __builtins__ doğrudan yerleşiklere (ve __import__'a) erişim verir.
        "__builtins__",
    }
)

# Biçim dizgesi (format string) içindeki "{... __dunder__ ...}" desenleri.
# Hem ``'{0.__globals__}'.format(f)`` hem de f-string sabit parçaları için.
# İki erişim biçimi de yakalanır:
#   * öznitelik notasyonu  → {0.__class__}, {x.__bases__}, {0.__class__.__mro__}
#   * köşeli-parantez (subscript) notasyonu → {0[__class__]}, {x[__dict__]},
#     {0['__globals__']} — ``str.format`` bunları ``__getitem__`` çağrısına çevirir
#     ve dict/eşleme türlerinde dunder anahtarlarını sızdırabilir. Bu yüzden hem
#     tırnaklı hem tırnaksız köşeli-parantez biçimleri de reddedilir.
_BICIM_DUNDER_DESENI = re.compile(r"(?:\.\s*|\[\s*['\"]?)(__\w+__)")

# Erişimi yasak dunder öznitelikler (sandbox kaçışlarının temeli).
YASAKLI_DUNDER = frozenset(
    {
        "__globals__",
        "__class__",
        "__bases__",
        "__subclasses__",
        "__mro__",
        "__dict__",
        "__code__",
        "__builtins__",
        "__import__",
        "__getattribute__",
        "__base__",
        "__init_subclass__",
        "__reduce__",
        "__reduce_ex__",
        "__loader__",
        "__spec__",
    }
)

# Açıkça reddedilen modüller (izin listesinde olmasalar da ek açıklayıcı mesaj).
ACIKCA_YASAK_MODULLER = frozenset(
    {
        "os",
        "sys",
        "subprocess",
        "socket",
        "shutil",
        "pathlib",
        "io",
        "ctypes",
        "multiprocessing",
        "threading",
        "asyncio",
        "http",
        "urllib",
        "requests",
        "httpx",
        "pickle",
        "marshal",
        "importlib",
        "builtins",
        "code",
        "pty",
        "signal",
        "resource",
        "tempfile",
        "glob",
        "platform",
        "webbrowser",
    }
)


class _Bulucu(ast.NodeVisitor):
    def __init__(self) -> None:
        self.sebep = None  # type: str | None

    def _reddet(self, sebep: str) -> None:
        if self.sebep is None:
            self.sebep = sebep

    # --- içe aktarımlar ---
    def visit_Import(self, node: ast.Import) -> None:
        for ad in node.names:
            kok = ad.name.split(".")[0]
            if kok in ACIKCA_YASAK_MODULLER:
                self._reddet(f"Yasak modül içe aktarıldı: '{ad.name}'")
            elif kok not in IZINLI_MODULLER:
                self._reddet(f"İzin verilmeyen modül içe aktarıldı: '{ad.name}'")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        kok = (node.module or "").split(".")[0]
        if node.level and node.level > 0:
            self._reddet("Göreli içe aktarım (relative import) yasaktır.")
        elif kok in ACIKCA_YASAK_MODULLER:
            self._reddet(f"Yasak modülden içe aktarım: '{node.module}'")
        elif kok and kok not in IZINLI_MODULLER:
            self._reddet(f"İzin verilmeyen modülden içe aktarım: '{node.module}'")
        self.generic_visit(node)

    # --- isim kullanımı ---
    def visit_Name(self, node: ast.Name) -> None:
        # Tehlikeli yerleşikler VE içe aktarılmamış olsa bile tehlikeli modül
        # adları reddedilir. İkincisi kritiktir: koşucu eskiden ``os``/``sys``'i
        # ad alanına enjekte ettiğinden, ``import``suz ``os.system(...)`` AST'yi
        # atlatabiliyordu (RCE). Artık bare ``os``/``sys``/... adı da yasaktır.
        if node.id in YASAKLI_ISIMLER:
            self._reddet(f"Yasak yerleşik/isim kullanıldı: '{node.id}'")
        elif node.id in ACIKCA_YASAK_MODULLER:
            self._reddet(f"Yasak modül adı kullanıldı (içe aktarılmamış olsa bile): '{node.id}'")
        self.generic_visit(node)

    # Çerçeve/üreteç/coroutine/traceback iç-gözlem öznitelikleri (dunder OLMAYAN
    # kaçış vektörleri): örn. ``(x for x in []).gi_frame.f_builtins`` gerçek
    # yerleşiklere ulaşmayı dener. Sertleştirme; gerçek sınır yine OS izolasyonu.
    YASAKLI_INTROSPEKSIYON = frozenset({
        "gi_frame", "gi_code", "gi_yieldfrom",
        "cr_frame", "cr_code", "cr_await",
        "ag_frame", "ag_code",
        "f_builtins", "f_globals", "f_locals", "f_back", "f_code", "f_trace",
        "tb_frame", "tb_next",
        "func_globals", "func_code",
    })

    # --- öznitelik erişimi (dunder + iç-gözlem kaçışları) ---
    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in YASAKLI_DUNDER or (
            node.attr.startswith("__") and node.attr.endswith("__")
        ):
            self._reddet(f"Yasak dunder öznitelik erişimi: '{node.attr}'")
        elif node.attr in self.YASAKLI_INTROSPEKSIYON:
            self._reddet(f"Yasak iç-gözlem (introspection) öznitelik erişimi: '{node.attr}'")
        self.generic_visit(node)

    # --- biçim dizgesi (format string) kaçışları ---
    # ``'{0.__globals__}'.format(f)`` gibi ifadeler AST'de dunder erişimi olarak
    # GÖRÜNMEZ: dunder adı yalnızca dizge sabitinin içinde metin olarak durur ve
    # ``str.format`` çağrı anında öznitelik erişimine dönüşür. Bu yüzden tüm dizge
    # sabitlerini ve f-string parçalarını tarayıp gömülü dunder desenlerini yakalarız.
    def _dizgede_dunder_denetle(self, deger: object) -> None:
        if not isinstance(deger, str):
            return
        for dunder in _BICIM_DUNDER_DESENI.findall(deger):
            self._reddet(
                f"Biçim dizgesinde gömülü dunder erişimi: '{dunder}'"
            )

    def visit_Constant(self, node: ast.Constant) -> None:
        self._dizgede_dunder_denetle(node.value)
        self.generic_visit(node)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        # f-string'lerin sabit metin parçaları da biçim dizgesi gibi taranır;
        # ifade parçaları (FormattedValue) zaten visit_Attribute ile yakalanır.
        for parca in node.values:
            if isinstance(parca, ast.Constant):
                self._dizgede_dunder_denetle(parca.value)
        self.generic_visit(node)

    # --- abonelik yoluyla dunder erişimi: x['__class__'] ---
    def visit_Subscript(self, node: ast.Subscript) -> None:
        sabit = None
        if isinstance(node.slice, ast.Constant):
            sabit = node.slice.value
        # Py3.8 uyumu için Index sarmalayıcısı
        elif isinstance(node.slice, ast.Index) and isinstance(node.slice.value, ast.Constant):  # type: ignore[attr-defined]
            sabit = node.slice.value.value
        if isinstance(sabit, str) and sabit.startswith("__") and sabit.endswith("__"):
            self._reddet(f"Abonelikle dunder erişimi: '{sabit}'")
        self.generic_visit(node)


def guvenli_mi(kod: str) -> Tuple[bool, str]:
    """Üretilen kodun çalıştırılması güvenli mi?

    Döner: ``(guvenli, sebep)``. Güvenliyse ``sebep`` boş dizedir; değilse
    insan-okur bir reddetme gerekçesidir.
    """
    if not kod or not kod.strip():
        return False, "Boş kod."

    try:
        agac = ast.parse(kod)
    except SyntaxError as hata:
        return False, f"Söz dizimi hatası (parse edilemedi): {hata}"

    # `def beceri(girdi)` tanımı zorunlu.
    beceri_tanimi_var = any(
        isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d.name == "beceri"
        for d in ast.walk(agac)
    )
    if not beceri_tanimi_var:
        return False, "Kod, 'def beceri(girdi): ...' fonksiyonunu tanımlamıyor."

    bulucu = _Bulucu()
    bulucu.visit(agac)
    if bulucu.sebep:
        return False, bulucu.sebep

    return True, ""
