# Katkı Rehberi / Contributing

Teşekkürler! / Thanks for considering a contribution.

## Türkçe

`beceri-ustasi`, **LLM tarafından üretilen kodu çalıştıran** bir araç olduğundan,
katkılarda **güvenlik önceliklidir**. Lütfen şu kurallara uyun:

1. **Doğrulayıcıyı zayıflatmayın.** `src/beceri_ustasi/dogrulayici.py` içindeki
   izin/yasak listelerini genişletirken, kaçış (sandbox escape) yüzeyi açmadığınızdan
   emin olun ve mutlaka test ekleyin.
2. **Becerileri asla ana süreçte çalıştırmayın.** Her zaman `KumHavuzu` (alt-süreç)
   kullanılmalıdır.
3. **Python 3.9 uyumu.** Tüm modüller `from __future__ import annotations` kullanır.
4. **Çevrimdışı test edilebilirlik.** Yeni özellikler `SahteLLM` ile ağ olmadan test
   edilebilmelidir.

### Geliştirme ortamı

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest -q
.venv/bin/python ornek.py
```

### Beceri sözleşmesi (skill contract)

Her beceri şu fonksiyonu tanımlar:

```python
def beceri(girdi: dict):
    ...  # JSON-serileştirilebilir bir değer döndür
```

İsteğe bağlı bir `def test():` öz-testi de eklenebilir (ve şiddetle önerilir);
fabrika kurulumdan önce bu testi kum havuzunda çalıştırır.

## English

Because `beceri-ustasi` **executes LLM-generated code**, **safety comes first**:

1. **Don't weaken the validator.** When editing the allowlists in
   `dogrulayici.py`, make sure you don't open a sandbox-escape surface, and add tests.
2. **Never run skills in the main process** — always go through the `KumHavuzu`
   subprocess sandbox.
3. **Keep Python 3.9 compatibility** (`from __future__ import annotations`).
4. **Keep it offline-testable** via `SahteLLM`.

Open an issue before large changes. New code should come with tests under `tests/`.
