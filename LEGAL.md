# ⚖️ Hukuki Bilgilendirme ve Sorumluluk Reddi / Legal & Compliance Notice

> **TR:** Bu belge hukuki tavsiye değildir; genel bilgilendirme amaçlıdır. Bu yazılımı yayınlamadan veya ticari ya da kişisel-veri işleyen bir hizmette kullanmadan önce, KVKK ve ilgili mevzuat konusunda yetkin bir **avukata** danışın.
>
> **EN:** This document is **not legal advice** — it is general information. Before publishing this software or using it in any commercial or personal-data-processing service, consult a qualified Turkish **lawyer (avukat)** regarding KVKK and applicable law.

## 1. Yetkili Kullanım / Authorized Use Only
**TR:** Bu yazılımı yalnızca **sahibi olduğunuz veya açıkça yetkili olduğunuz** sistemler, hesaplar ve veriler üzerinde kullanın. Yetkisiz bilişim sistemine erişim, Türk Ceza Kanunu (TCK) m. 243–245 kapsamında suç olabilir.
**EN:** Use this software only on systems, accounts, and data you **own or are explicitly authorized** to use. Unauthorized access to information systems may be an offense under the Turkish Penal Code (TCK) arts. 243–245.

## 2. Kişisel Verilerin Korunması (KVKK) / Personal Data (Law No. 6698)
**TR:** Bu yazılımla kişisel veri (ad, TC kimlik, adres, iletişim, ses, sağlık vb.) işlerseniz **veri sorumlusu** sizsiniz: hukuki bir işleme dayanağınız olmalı, aydınlatma yükümlülüğünü yerine getirmeli, gerekiyorsa **VERBİS**'e kaydolmalısınız. **Sağlık ve biyometrik (ses dâhil) veriler özel nitelikli** olup kural olarak **açık rıza** gerektirir. Bu depo **hiçbir kişisel veri içermez/dağıtmaz**.
**EN:** If you process personal data (names, national ID, address, contact, voice, health, etc.) with this software, **you are the data controller**: you need a lawful basis, must provide a privacy notice, and may need to register with **VERBİS**. **Health and biometric data (including voice) are special categories** and generally require **explicit consent**. This repository **contains and distributes no personal data**.

## 3. Telif Hakkı (FSEK) ve Veri Setleri / Copyright & Datasets (Law No. 5846)
**TR:** Bu depo, üçüncü taraf veri setlerini ve modellerini **dağıtmaz; yalnızca referans verir veya kaynağından indirir.** Yazılıma sağladığınız her veri (haber metni, yorum, doküman vb.) için telif ve lisans uygunluğundan **siz sorumlusunuz**. Haber makaleleri, ürün yorumları ve kitaplar telifle korunur; izinsiz çoğaltma/yayma ihlal oluşturabilir.
**EN:** This repository **does not redistribute** third-party datasets or models — it only references them or downloads them from source. **You are responsible** for the copyright/license compliance of any data you supply (news text, reviews, documents, etc.). News articles, product reviews, and books are copyrighted; reproducing/redistributing them without permission may infringe.

## 4. Mesleki Tavsiye Değildir / Not Professional Advice
**TR:** Hukuki, tıbbi veya finansal içerik/çıktılar yalnızca bilgilendirme amaçlıdır ve avukat, hekim veya lisanslı danışman tavsiyesi yerine geçmez.
**EN:** Any legal, medical, or financial content/outputs are informational only and are not a substitute for advice from a lawyer, physician, or licensed advisor.

## 5. Garanti Yok / No Warranty
**TR:** Yazılım MIT Lisansı altında "**olduğu gibi**" sağlanır; doğruluk, uygunluk veya kesintisizlik garantisi verilmez. Kullanım riski size aittir.
**EN:** Provided "**as is**" under the MIT License, without warranty of accuracy, fitness, or availability. Use at your own risk.

## 6. Bu Projeye Özel / Project-Specific
**TR:** Bu araç bir LLM'in ÜRETTİĞİ kodu (becerileri) yerel olarak çalıştırır. **AST doğrulayıcı + kısıtlı ad alanı bir GÜVENLİK SINIRI DEĞİL, yalnızca en iyi çaba SERTLEŞTİRMEDİR** ve atlatılabilir (izin verilen modüller `os`/`sys`'i yeniden dışa aktarabilir; örn. `random._os`). GERÇEK sınır **OS-düzeyi izolasyondur** ve araç **VARSAYILAN OLARAK KAPALI-DURUMDADIR (fail-closed)**: OS izolasyonu (Linux'ta `bubblewrap`/`bwrap` — otomatik ağsız kum havuzu) yoksa ya da `--guvensiz` / `guvensiz_ortam=True` ile açıkça onay verilmediyse üretilen kod **çalıştırılmaz**. `--guvensiz`'i **YALNIZCA tek kullanımlık/izole bir ortamda** (konteyner veya VM) kullanın; üretim için konteyner/VM tavsiye edilir. Her durumda, üretilen kodu çalıştırmadan önce **gözden geçirin**; bir LLM kullanırsanız o servisin şartlarını inceleyin.
**EN:** This tool runs LLM-GENERATED code (skills) locally. **The AST validator + restricted namespace are best-effort HARDENING, NOT a security boundary**, and can be bypassed (allowed modules can re-export `os`/`sys`, e.g. `random._os`). The REAL boundary is **OS-level isolation**, and the tool is **fail-closed by default**: it will NOT run generated code unless OS isolation is available (`bubblewrap`/`bwrap` on Linux — an automatic net-none sandbox) or you explicitly opt in with `--guvensiz` / `guvensiz_ortam=True`. Use `--guvensiz` **ONLY in a disposable/isolated environment** (container or VM); containers/VMs are recommended for production. In all cases, **review** generated code before running; if you use an LLM, review that service's terms.

---
*Sorular için bir avukata danışın. / For questions, consult a lawyer.*
