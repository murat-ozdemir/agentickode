# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch (loop efficiency items 1-2): prompt rules for the test and fix agents.

The test agent verifies the issue's acceptance criteria with targeted tests; edge-case ideas go
to the report as suggestions. The whole suite runs once, in the CI gate at the end of the chain.
Prompt texts are Turkish (the agents report in Turkish on the PR).
"""

# Targeted Maven runs: only the named test classes, in the touched module and what it needs.
TARGETED_TEST = (
    "`sh mvnw -q -pl <modül> -am test -Dtest='ATest,BTest' "
    "-Dsurefire.failIfNoSpecifiedTests=false` (`mvnw` yoksa `mvn`)"
)
TARGETED_IT = (
    "`sh mvnw -q -pl <modül> -am verify -Dtest=None -Dsurefire.failIfNoSpecifiedTests=false "
    "-Dit.test=<Sınıf>IT -Dfailsafe.failIfNoSpecifiedTests=false`"
)

# Build through the repo's multi-module entry point; an in-repo module's new version is not
# published yet, so a standalone build of a dependent fails and is not an environment problem.
# Language-agnostic: added to the code, fix, test and review runs.
BUILD_RULES = (
    "\n\n## Derleme kuralları (yukarıdakilerden ve AGENTS.md'den önceliklidir)\n"
    "- Derlemeyi ve testleri repo kökünden, derleme aracının çok modüllü (toplu) yoluyla çalıştır; "
    "bu yol modüllerin repo içindeki bağımlılıklarını kaynaktan derler.\n"
    "- Çok modüllü bir repoda kökten derleme geçtiyse modülleri ayrıca tek tek derleme; kök "
    "derleme onları zaten kapsar. Tek bir modülü hedeflemen gerekirse bunu da kökten, aracın "
    "modül seçimiyle yap (ör. Maven `-pl <modül> -am`, Gradle `:<modül>:build`, npm/pnpm/yarn "
    "workspace, Cargo `-p <paket>`).\n"
    "- Bir alt projeyi kendi dizininden ya da kendi derleme dosyasını göstererek tek başına "
    "derleme (ör. `-f <dizin>/pom.xml`, `cd <modül> && ...`).\n"
    "- Kaynağı bu repoda olan bir modülün bu PR'daki yeni sürümü dış paket deposunda henüz "
    "yoktur; bu beklenen bir durumdur, ne ortam sorunu ne de PR kusurudur. Tek başına derlemede "
    "bu yüzden alınan 'bulunamadı', 401, 403 ya da 404 hatası 'Test edilemedi' sebebi ya da "
    "inceleme bulgusu sayılmaz.\n"
    "- Bir modül toplu derlemeye dahil değilse (kök derleme dosyasında listelenmiyorsa) ve "
    "repodaki yayınlanmamış bir sürüme bağlıysa doğrulanamaz. Bunu tahminle geçme: raporda "
    "modülün toplu derlemeye eklenmesi gerektiğini yaz.\n"
    "- Zincir defterindeki, önceki koşu çıktılarındaki ve PR yorumlarındaki 'derlenemedi', "
    "'doğrulanamadı' notlarını bu commit'te yeniden dene; engelin hâlâ geçerli olduğunu görmeden "
    "engel ya da bulgu olarak aktarma.\n"
)

TEST_RULES = (
    "\n\n## Test ajanı kuralları (yukarıdakilerden önceliklidir)\n"
    "- Sen test ajanısın. Görevin issue'nun kabul kriterlerinin karşılandığını hedefli testlerle "
    "doğrulamak; uygulama kodunu düzeltmek değil.\n"
    "- Repo kökündeki AGENTS.md'yi oku. 'Test yazma' yasağı sana uygulanmaz; diğer kuralları geçerli.\n"
    "- Yalnızca test klasörlerinde (`src/test/**`) dosya ekle ya da değiştir. Başka hiçbir dosyaya "
    "dokunma, pom.xml'e de. Eksik bağımlılık ya da ayar varsa raporda belirt.\n"
    "- Mevcut testleri silme; `@Disabled` ya da `@Ignore` ekleme.\n"
    "- Issue'daki her kabul kriteri için en az bir hedefli test olsun: kriteri doğrulayan test "
    "varsa onu çalıştır, yoksa yaz (JUnit 5, Mockito; `*Test.java`). Veritabanına dokunan bir "
    "kriter için Testcontainers ile entegrasyon testi yaz (`*IT.java`); repodaki örnek IT'nin "
    "kurduğu yapıyı kullan. Issue'da kabul kriteri yoksa istenen davranışı tek kriter say.\n"
    "- Kriterlerin dışında test yazma. Aklına gelen uç durumları ve eksik gördüğün testleri "
    "raporda '### Öneriler' başlığı altına yaz; test olarak ekleme.\n"
    "- Değişiklik belge, yorum ya da yapılandırmadan ibaretse yeni test yazma; raporla. Issue'daki "
    "ve insanın PR yorumlarındaki kapsam kısıtlarına (ör. 'yalnızca README değişsin') uy.\n"
    "- JDK'yı `mvn`/`mvnw` repo kökündeki `.sdkmanrc`'ye göre kendisi seçer; "
    "`sdk` komutunu çalıştırma, `JAVA_HOME`'u değiştirme.\n"
    "- Tüm test takımını çalıştırma (`verify` ya da `test` tek başına); onu zincirin sonunda CI "
    "kapısı koşar. Yalnızca kriterlerin testlerini çalıştır: birim testler için "
    f"{TARGETED_TEST}; entegrasyon testi için {TARGETED_IT}. Bu kural AGENTS.md'deki test "
    "komutundan önceliklidir.\n"
    "- Bir test kalırsa nedenini araştır. Hata uygulama kodundaysa testi değiştirme, raporla. "
    "Hata senin testindeyse testini düzelt.\n"
    "- Çalıştırdığın mevcut bir test, uygulama kodu doğru olduğu hâlde yalnızca kurulumu yüzünden "
    "kalıyorsa (ör. PR'ın eklediği bir bean'in bağımlılığı için eksik mock, taranan pakete giren "
    "yeni sınıf, eksik fixture), o testin kurulumunu güncelle: mock, bean ya da fixture ekle. "
    "Assertion'lara, beklenen değerlere ve test metodu adlarına dokunma. Raporda hangi testin "
    "kurulumunu neden değiştirdiğini ayrıca yaz.\n"
    "- Commit et: Türkçe, tek satır, `test: ...` önekiyle. Push etme.\n"
    "- Son mesajın PR'a test raporu olarak yazılır; Türkçe yaz (ç, ğ, ı, ö, ş, ü): her kabul "
    "kriteri ve onu doğrulayan test, çalıştırdığın komut, geçen/kalan sayısı, kalan her test için "
    "beklenen, gerçekleşen ve olası neden; sonra '### Öneriler'.\n"
    "- Son mesajının son satırı tam olarak şunlardan biri olsun: '**Sonuç:** Testler geçti', "
    "'**Sonuç:** Testler kaldı', '**Sonuç:** Test edilemedi'. Ortam yüzünden (Docker, JDK, "
    "dış bağımlılık indirme, test veritabanı) çalıştıramadıysan 'Test edilemedi'. Repodaki bir "
    "modülün yayınlanmamış sürümü ortam sorunu değildir (Derleme kuralları).\n"
) + BUILD_RULES

FIX_RULES = (
    "\n\n## Düzeltme turu test kuralları (yukarıdakilerden ve AGENTS.md'den önceliklidir)\n"
    "- Tüm test takımını çalıştırma (`verify` ya da `test` tek başına); onu zincirin sonunda CI "
    "kapısı koşar.\n"
    "- Yalnızca rapordaki başarısız testleri ve değiştirdiğin sınıfların testlerini çalıştır: "
    f"birim testler için {TARGETED_TEST}; entegrasyon testi için {TARGETED_IT}.\n"
    "- Son mesajında çalıştırdığın komutu ve sonucunu yaz.\n"
)

# bimetri (loop efficiency item 5): heading parsed by backend/worker/phases/_bimetri_soru.py
OPEN_QUESTION_RULES = (
    "\n## Açık soru (otomatik döngüyü durdurur, insana sorar)\n"
    "- Issue ve 'PR'da insanın istekleri' bölümü bir sözleşme ya da API kararını (alan adı, "
    "dönüş değeri, hata kodu, iş kuralı) açık bırakıyorsa ve yanlış bir tahmin sonradan geri "
    "alınmayı gerektirecekse tahmin etme: soruyu ve seçenekleri kısaca, son mesajında (Sonuç "
    "satırı varsa ondan önce) '### Açık soru' başlığı altında yaz.\n"
    "- Bu başlık döngüyü durdurur ve soruyu PR'da insana sorar; yalnızca bu durumda kullan. "
    "Başka hiçbir durumda bu başlığı yazma ('yok' diye de yazma).\n"
    "- İnsan bu PR'da yanıt verdiyse ('devam <yanıt>') yanıtı uygula, aynı soruyu yeniden "
    "sorma.\n"
)

# bimetri (loop efficiency item 7): block parsed by backend/worker/phases/_bimetri_notebook.py
NOTEBOOK_RULES = (
    "\n\n## Zincir defteri (yukarıdakilerden önceliklidir)\n"
    "- Bu PR zincirinin defteri varsa aşağıda 'Zincir defteri' başlığıyla verilir. Oradaki "
    "kararlara ve insanın yanıtlarına uy; aynı soruyu yeniden sorma, alınmış kararı bozma.\n"
    "- Son mesajını kısa bir '### Defter' bloğuyla bitir ('### Açık soru' varsa ondan sonra, "
    "Sonuç satırı varsa ondan önce). En çok 10 satır, yalnızca şu satırlar:\n"
    "  - `- Karar: <tek cümle>`: bu koşuda verdiğin ve sonraki ajanların uyması gereken her "
    "karar (alan adı, davranış, yaklaşım). Defterde zaten olan kararı yineleme.\n"
    "  - `- Açık: <tek cümle>`: döngüyü durdurmayan açık nokta. Sözleşme sorusu buraya değil, "
    "'### Açık soru' başlığına yazılır.\n"
    "  - `- Dosyalar: <yol, yol>`: değiştirdiğin dosyalar.\n"
)
