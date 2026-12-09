# Kurulum Rehberi

Bu rehberi bir kez uygularsınız; sonra sistem her gün kendi kendine çalışır.
Bütün hesapları **marka Gmail'iyle** (quizmachine.official@gmail.com) açın. Şifreleri ve anahtarları
**sadece** GitHub'daki "Secrets" bölümüne girin; sohbete, e-postaya ya da dosyalara yazmayın.

## Sistem nasıl çalışıyor?

| Saat (TR) | Ne olur |
|---|---|
| Her akşam 21:00 | Ertesi günün soruları yazılır, kontrol edilir, tüm videolar ve görseller üretilir. YouTube videoları zamanlanmış olarak yüklenir. Size özet e-postası gelir. |
| Ertesi gün, belirlenen saatlerde | Instagram Reel, story ve carousel'ler paylaşılır. YouTube videoları zamanında kendiliğinden yayına girer. |
| Her sabah 07:00 | Dünün raporu e-postayla gelir. |

Beğenmediğiniz bir gün olursa: **Actions → Günü iptal et → Run workflow → tarih** (e-postada bağlantısı var).

## GitHub Secrets nereye girilir?

Depo sayfası → **Settings (Ayarlar) → Secrets and variables → Actions → New repository secret**.
Her anahtar için "Name" kutusuna aşağıdaki adı, "Secret" kutusuna değeri yazın.

| Name | Ne | Adım |
|---|---|---|
| `ANTHROPIC_API_KEY` | Soruları yazan yapay zeka | 1 |
| `MAIL_USER` | quizmachine.official@gmail.com | 2 |
| `MAIL_APP_PASSWORD` | Gmail uygulama şifresi | 2 |
| `MAIL_TO` | Bildirimlerin gideceği adres | 2 |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET` | YouTube izin bilgileri | 3 |
| `YT_REFRESH_TOKEN_TR`, `YT_REFRESH_TOKEN_EN` | Her kanalın erişim anahtarı | 3 |
| `IG_TOKEN_TR`, `IG_TOKEN_EN` | Instagram erişim anahtarları | 4 |
| `IG_USER_ID_TR`, `IG_USER_ID_EN` | (isteğe bağlı) Instagram hesap numaraları | 4 |
| `GH_PAT` | Instagram anahtarlarını otomatik yenilemek için | 5 |

## 1. Anthropic API anahtarı
1. console.anthropic.com → **API Keys → Create Key**, adı `quiz-otomasyon`.
2. Gösterilen anahtarı kopyalayıp doğrudan GitHub'a `ANTHROPIC_API_KEY` olarak girin. (Bir daha gösterilmez.)
3. **Billing → Usage limits** bölümünden aylık harcama sınırı koyun (örneğin 30 $). Böylece sürpriz fatura olmaz.

## 2. E-posta bildirimleri
1. Marka Gmail'inde iki adımlı doğrulama açık olmalı.
2. myaccount.google.com → arama kutusuna **"Uygulama şifreleri"** → uygulama adı `quiz` → **Oluştur**.
3. 16 haneli şifreyi `MAIL_APP_PASSWORD` olarak girin. `MAIL_USER` ve `MAIL_TO` için marka Gmail adresini yazın
   (isterseniz `MAIL_TO` olarak bildirimleri okuyacağınız başka bir adres).

## 3. YouTube
**A) Google Cloud projesi**
1. console.cloud.google.com → yeni proje: `quiz-otomasyon`.
2. **APIs & Services → Library → YouTube Data API v3 → Enable**.
3. **OAuth consent screen**: User type **External**, uygulama adı `Quiz Otomasyon`, destek e-postası marka Gmail.
   Kapsam (scope) olarak `youtube.upload` ve `youtube` ekleyin. **Publishing status: In production** yapın
   (Testing modunda anahtarlar 7 günde bir geçersiz olur).
4. **Credentials → Create credentials → OAuth client ID → Web application**.
   Authorized redirect URI: `https://developers.google.com/oauthplayground`
   Çıkan Client ID ve Client secret'ı `YT_CLIENT_ID` ve `YT_CLIENT_SECRET` olarak girin.

**B) Her kanal için erişim anahtarı (iki kez yapılır: TR ve EN)**
1. developers.google.com/oauthplayground → sağ üstte dişli → **Use your own OAuth credentials** → Client ID/secret'ı girin.
2. Sol kutuya şunu yazın: `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube` → **Authorize APIs**.
3. Google hesap seçerken marka Gmail'i, ardından **kanalı** seçin (Quiz Makinesi ya da Quiz Machine).
   "Google bu uygulamayı doğrulamadı" uyarısında **Gelişmiş → devam et** deyin (uygulama sizin).
4. **Exchange authorization code for tokens** → çıkan **Refresh token**'ı `YT_REFRESH_TOKEN_TR` (ya da `_EN`) olarak girin.

**C) Denetim başvurusu (önemli)**
Denetimden geçmemiş projelerin yüklediği videolar **gizli** kalır. Başvuru formu:
https://support.google.com/youtube/contact/yt_api_form — "kendi kanallarıma otomatik yükleme" amacını yazın.
Denetim sonuçlanana kadar YouTube adımı için ara çözümü birlikte kuracağız.

## 4. Instagram (Unified Login — anahtarın süresi dolmaz)
1. İki Instagram hesabını da **İşletme (Business)** hesabına çevirin.
2. developers.facebook.com → **Uygulamalarım → Uygulama oluştur** → kullanım durumu: **Instagram'da mesajlaşma ve içerik yönetimi**.
3. Uygulamayı ayrı bir **iş portföyüne** (Quiz Machine) bağlayın; Unified Login sekmesi bunu ister.
4. **Customize → API setup with Unified login → Create new configuration → Use this configuration**;
   Redirect URL olarak herhangi bir HTTPS adresi (ör. `https://github.com/quizmachine-official`) kaydedin.
5. **Roles → Add People → Instagram Tester** ile iki hesabı ekleyin; her hesapta
   instagram.com/accounts/manage_access/ → **Test kullanıcısı davetleri** bölümünden daveti kabul edin.
6. **Generate access tokens** bölümünde her hesap için **Generate token** → anahtar yalnızca bir kez gösterilir;
   doğrudan `IG_TOKEN_TR` / `IG_TOKEN_EN` olarak GitHub Secrets'a girin.
7. Hesap numaraları gerekmez; sistem kullanıcı adından bulur. Kontrol için Actions → **Instagram bağlantı kontrolü** → Run workflow.

## 5. Anahtar yenileme izni (GH_PAT) — Unified Login kullanılıyorsa GEREKMEZ
Yalnızca eski Instagram Login anahtarları (60 günde dolar) için. Gerekirse:
GitHub → profil resmi → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**
- Repository access: **Only select repositories → quiz-otomasyon**
- Permissions → Repository permissions → **Secrets: Read and write**
- Süre: 1 yıl. Çıkan anahtarı `GH_PAT` olarak girin. (Bir yıl sonra yenilemeniz gerekir; takvime not alın.)

## 6. İlk test
1. Depo → **Actions** sekmesi → "Günlük üretim" → **Run workflow** (tarih boş = yarın).
2. 20-30 dakika sonra özet e-postası gelir. Videolar Actions sayfasındaki çalıştırmanın altında "content-..." paketinde.
3. Her şey yolundaysa sistem bundan sonra her gün kendisi çalışır.

## Maliyet ve sınırlar
- **GitHub Actions:** Özel depolarda ayda 2.000 dakika ücretsiz; sistem yaklaşık 900-1.200 dakika kullanır.
- **Anthropic API:** Kullandıkça ödeme; koyduğunuz aylık sınırı aşamaz.
- **Instagram:** Hesap başına günde en fazla 50 paylaşım (biz günde 4-5 kullanıyoruz).

## Ayarları değiştirmek
- Paylaşım saatleri, müzikler: `config/channels.yaml`
- Takvim (tema, seri, başlık): `config/calendar.csv` — takvimde olmayan günler için sistem kendisi tema seçer.
- Klişe listesi: `data/kliseler.txt`
