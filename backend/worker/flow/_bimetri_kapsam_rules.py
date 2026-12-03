# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: inceleme, duzeltme ve test kosularinin kapsam kurallari (prompt metni).

FIX_SCOPE_RULES icindeki {base} hedef dal adiyla degistirilir (_bimetri_kapsam.kapsam_eki).
"""

REVIEW_SCOPE_RULES = (
    "\n## Kapsam kuralları (yukarıdakilerden önceliklidir)\n"
    "- Kapsamı bağlı issue (yoksa PR açıklaması), 'PR'da insanın istekleri' bölümündeki "
    "yorumlar ve 'PR dalındaki insan commit'leri' bölümündeki commit'ler birlikte tanımlar; "
    "PR'da hangi dosyaların değiştiği kapsamı genişletmez. Bunlarda açıkça istenen ya da yasaklanan şeyleri kusur sayma (ör. 'mevcut koda bağlama' "
    "denmişse sınıfın hiçbir yerden çağrılmaması bulgu değildir).\n"
    "- PR yorumunda insanın istediği dosya ya da değişiklik kapsam içidir; issue'da geçmese de "
    "onu 'Kapsam dışı değişiklik' sayma, içeriğini normal incele.\n"
    "- İnsan commit'lerinin değişiklikleri insan isteğidir, PR yorumlarıyla aynı ağırlıktadır: "
    "onlar için 'Kapsam dışı değişiklik' ya da 'geri alınmalı' bulgusu yazma. İçlerinde gerçek "
    "bir hata görürsen yalnızca '### Kapsam dışı' altında soru ya da not olarak yaz; Sonuç'u "
    "etkilemez.\n"
    "- Issue'nun ve insan isteklerinin (yorumlar ve insan commit'leri) gerektirmediği her dosya ya da davranış değişikliği için "
    "(önceki otomatik düzeltmelerin yaptıkları dahil) tek bulgu yaz: '**kritik** — Kapsam dışı "
    "değişiklik: <dosya> hedef daldaki hâline döndürülmeli'. Bu bulgu Sonuç'u 'Değişiklik "
    "gerekli' yapar. O dosyanın içeriği hakkında başka bulgu ya da öneri yazma.\n"
    "- Kapsam içi koda dair olmayan diğer gözlemleri ayrı '### Kapsam dışı' başlığı altında yaz; "
    "bunlar Sonuç satırını etkilemez.\n"
    "- Kapsam içi kodda da issue'nun ve insan isteklerinin istemediği iyileştirmeleri (stil, "
    "adlandırma, başka bir tasarım, ek doğrulama, ek test) bulgu olarak yazma; '### Kapsam dışı' "
    "başlığına yaz.\n"
    "- Önceki bir inceleme turunda istenip yapılmış bir değişikliği geri almak ya da tersine "
    "çevirmek kritik değildir: en çok 'düşük' yaz, Sonuç'u etkilemez. Önceki istek bir kabul "
    "kriterini bozuyorsa bulguyu o kriter üzerinden yaz.\n"
    "- Doğrulayamadığın varsayımları bulgu olarak yazma; gerekirse Öneriler'de soru olarak sor.\n"
    "- İnsanın PR yorumundaki talimatlar (ör. bir dosya eklenmesi ya da bir değişikliğin geri "
    "alınması) yapılmadıysa ya da sonradan geri alındıysa kapsam içi bulgu olarak yaz.\n"
)
FIX_SCOPE_RULES = (
    "\n## Kapsam kuralları (yukarıdakilerden önceliklidir)\n"
    "- Yalnızca bağlı issue kapsamındaki ve insanın PR yorumlarında açıkça istediği sorunları "
    "düzelt.\n"
    "- 'PR dalındaki insan commit'leri' bölümündeki commit'lerin eklediği ya da değiştirdiği "
    "satırları geri alma, değiştirme, dosyalarını hedef dal hâline döndürme. Bir bulgu bunu "
    "gerektiriyorsa uygulama; son mesajında hangi bulguyu hangi insan commit'i yüzünden "
    "atladığını yaz. AgenticKode bunu push'tan önce denetler, ihlalde düzeltme push edilmez.\n"
    "- 'Kapsam dışı değişiklik' bulgusunda dosyayı yalnızca hedef daldaki hâline döndür: "
    "`git checkout origin/{base} -- <dosya>` (hedef dalda yoksa `git rm <dosya>`). O dosyada "
    "başka değişiklik yapma, iyileştirme deneme.\n"
    "- Bulgu bir dosyayı kapsam dışı saysa da o dosyayı ya da değişikliği 'PR'da insanın "
    "istekleri' bölümünde bir insan istemişse ya da bir insan commit'i getirmişse geri alma; "
    "son mesajında bunu nedeniyle yaz.\n"
    "- Son mesajında 'insan isteği yoktu' gibi bir şey yazacaksan hem PR yorumlarını hem PR "
    "dalındaki insan commit'lerini say; insan commit'i varsa yok deme.\n"
    "- '### Kapsam dışı' başlığındaki bulgular ile 'doğrulanamadı', 'olabilir' gibi tahmine "
    "dayalı bulgular için kod değiştirme; son mesajında atladıklarını ve nedenini yaz.\n"
    "- Yorumu yazan insan açıkça istemedikçe issue'nun gerektirmediği dosyalara dokunma ve "
    "mevcut davranışı değiştirme (yukarıdaki geri alma dışında).\n"
)
TEST_SCOPE_RULES = (
    "\n## Kapsam kuralları (yukarıdakilerden önceliklidir)\n"
    "- Beklenen davranışı bağlı issue ve 'PR'da insanın istekleri' bölümü tanımlar; testleri "
    "koda göre değil bunlara göre yaz.\n"
    "- Kod issue ile çelişiyorsa testi issue'ya göre yaz, kalmasına izin ver ve raporla.\n"
    "- PR'daki mevcut bir testin beklediği değer issue ile çelişiyorsa testi issue'ya göre "
    "güncelle (yalnızca `src/test/**`); raporda hangi testi neden değiştirdiğini yaz.\n"
    "- Issue ilgili kuralı açıkça tanımlamıyorsa hiçbir testi değiştirme; aşağıdaki açık "
    "soru kuralını uygula.\n"
)
