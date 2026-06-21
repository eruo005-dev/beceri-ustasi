"""Beceri Ustası — kendi becerilerini yazan, test eden ve kuran Türkçe yapay zeka ajanı.

Skill Master — a Turkish-first AI agent that writes, tests, and installs its own skills.
"""
from __future__ import annotations

from .beceri import Beceri
from .kutuphane import BeceriKutuphanesi
from .dogrulayici import guvenli_mi
from .calistirici import KumHavuzu, CalismaSonucu
from .uretici import BeceriUretici, UretimSonucu
from .kurator import Kurator
from .ajan import UstaAjan, AjanSonucu
from .llm import OpenAIUyumluLLM, SahteLLM

__all__ = [
    "Beceri",
    "BeceriKutuphanesi",
    "guvenli_mi",
    "KumHavuzu",
    "CalismaSonucu",
    "BeceriUretici",
    "UretimSonucu",
    "Kurator",
    "UstaAjan",
    "AjanSonucu",
    "OpenAIUyumluLLM",
    "SahteLLM",
]

__version__ = "0.1.0"
