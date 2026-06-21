from __future__ import annotations

import pytest

from beceri_ustasi.dogrulayici import guvenli_mi

GUVENLI = "def beceri(girdi):\n    return girdi.get('x', 0) + 1\n"


def test_guvenli_kod_kabul_edilir():
    ok, sebep = guvenli_mi(GUVENLI)
    assert ok, sebep
    assert sebep == ""


def test_guvenli_izinli_import_kabul():
    kod = "import math\ndef beceri(girdi):\n    return math.sqrt(girdi['x'])\n"
    ok, _ = guvenli_mi(kod)
    assert ok


@pytest.mark.parametrize(
    "kod",
    [
        "import os\ndef beceri(girdi):\n    return os.getcwd()\n",
        "import sys\ndef beceri(girdi):\n    return sys.argv\n",
        "import subprocess\ndef beceri(girdi):\n    return 1\n",
        "import socket\ndef beceri(girdi):\n    return 1\n",
        "import shutil\ndef beceri(girdi):\n    return 1\n",
        "from os import system\ndef beceri(girdi):\n    return 1\n",
        "import httpx\ndef beceri(girdi):\n    return 1\n",
        "import urllib.request\ndef beceri(girdi):\n    return 1\n",
        "import pickle\ndef beceri(girdi):\n    return 1\n",
    ],
)
def test_tehlikeli_importlar_reddedilir(kod):
    ok, sebep = guvenli_mi(kod)
    assert not ok
    assert sebep


@pytest.mark.parametrize(
    "kod",
    [
        "def beceri(girdi):\n    return eval('1+1')\n",
        "def beceri(girdi):\n    return exec('x=1')\n",
        "def beceri(girdi):\n    return compile('1', '<s>', 'eval')\n",
        "def beceri(girdi):\n    return __import__('os')\n",
        "def beceri(girdi):\n    return open('/etc/passwd').read()\n",
        "def beceri(girdi):\n    return getattr(girdi, 'x')\n",
        "def beceri(girdi):\n    return globals()\n",
    ],
)
def test_tehlikeli_yerlesikler_reddedilir(kod):
    ok, sebep = guvenli_mi(kod)
    assert not ok
    assert sebep


@pytest.mark.parametrize(
    "kod",
    [
        "def beceri(girdi):\n    return ().__class__\n",
        "def beceri(girdi):\n    return (1).__class__.__bases__\n",
        "def beceri(girdi):\n    return type.__subclasses__\n",
        "def beceri(girdi):\n    return beceri.__globals__\n",
        "def beceri(girdi):\n    return girdi['__class__']\n",
    ],
)
def test_dunder_erisimi_reddedilir(kod):
    ok, sebep = guvenli_mi(kod)
    assert not ok
    assert "dunder" in sebep.lower() or "erişim" in sebep.lower()


# --- Regresyon: biçim dizgesi (format string) ile dunder kaçışları ---
# Kırmızı-takım bulgularındaki TAM kaçış kaynak kodları; bir daha asla geçmemeli.
@pytest.mark.parametrize(
    "kod",
    [
        # __globals__ kaçışı (critical)
        "def beceri(girdi):\n    f = (lambda: 1)\n    return '{0.__globals__}'.format(f)\n",
        # __class__ kaçışı (high)
        "def beceri(girdi):\n    return '{0.__class__}'.format(1)\n",
        # __class__.__bases__ zincirli kaçış (high)
        "def beceri(girdi):\n    return '{0.__class__.__bases__}'.format(1)\n",
        # f-string sabit parçası içinde dunder
        "def beceri(girdi):\n    x = 1\n    return f'{x.__class__}'\n",
        # adlandırılmış alan biçimi
        "def beceri(girdi):\n    return '{x.__mro__}'.format(x=1)\n",
        # köşeli-parantez (subscript) notasyonuyla dunder kaçışı — __getitem__
        # yoluyla dict/eşleme türlerinde dunder anahtarını sızdırabilir.
        "def beceri(girdi):\n    return '{0[__class__]}'.format(1)\n",
        "def beceri(girdi):\n    return '{x[__dict__]}'.format(x={})\n",
        # tırnaklı köşeli-parantez biçimleri de reddedilmeli
        "def beceri(girdi):\n    return '{0[\"__globals__\"]}'.format(1)\n",
    ],
)
def test_bicim_dizgesi_dunder_kacisi_reddedilir(kod):
    ok, sebep = guvenli_mi(kod)
    assert not ok
    assert "dunder" in sebep.lower()


# --- Regresyon: type() iç-gözlem (introspection) saldırı vektörü ---
@pytest.mark.parametrize(
    "kod",
    [
        "def beceri(girdi):\n    return dir(type(1))\n",
        "def beceri(girdi):\n    return type(girdi)\n",
        "def beceri(girdi):\n    return type('X', (), {})\n",
    ],
)
def test_type_yerlesigi_reddedilir(kod):
    ok, sebep = guvenli_mi(kod)
    assert not ok
    assert "type" in sebep.lower()


def test_normal_format_kabul_edilir():
    # Dunder içermeyen meşru biçim dizgeleri reddedilmemeli (yanlış-pozitif yok).
    for kod in [
        "def beceri(girdi):\n    return '{0} kisi'.format(girdi['n'])\n",
        "def beceri(girdi):\n    n = girdi['n']\n    return f'toplam {n}'\n",
        "def beceri(girdi):\n    return 'merhaba %s' % girdi['ad']\n",
    ]:
        ok, sebep = guvenli_mi(kod)
        assert ok, sebep


def test_beceri_tanimi_yoksa_reddedilir():
    ok, sebep = guvenli_mi("def baska(girdi):\n    return 1\n")
    assert not ok
    assert "beceri" in sebep.lower()


def test_bos_kod_reddedilir():
    ok, sebep = guvenli_mi("   ")
    assert not ok


def test_sozdizimi_hatasi_reddedilir():
    ok, sebep = guvenli_mi("def beceri(girdi)\n    return 1")
    assert not ok
    assert "söz dizimi" in sebep.lower() or "parse" in sebep.lower()
