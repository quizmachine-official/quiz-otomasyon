# Haftalık soru yazımı (Claude zamanlanmış görevi için talimat)

Bu dosya, her hafta çalışan Claude görevinin uyguladığı talimattır. Görev, önümüzdeki 7 günün
soru setlerini iki dilde yazar ve `sets/` klasörüne kaydeder. Günlük üretim (GitHub Actions) bu dosyaları kullanır.

## Günde 2 video (kullanıcı isteği, 21 Aralık 2026)
Her gün iki uzun video çıkar: **ana video** (`config/calendar.csv`, set dosyası `sets/TARİH_DİL.json`, TR 18:00)
ve **ikinci video** (`config/calendar_b.csv`, set dosyası `sets/TARİH_DİL_b.json`, TR 13:00). Yani haftada
Türkçe için haftada 14 set yazılır. **Global (İngilizce) kanal günde TEK video yayınlar** (kullanıcı kararı):
İngilizce için sadece ana setler (`_en.json`) yazılır, `_en_b.json` YAZILMAZ; calendar_b.csv'deki en_theme kullanılmaz. Seriler (81 İl, Ülkeler, Futbol Günü, ünlü serileri) ana takvimde kalır;
ikinci takvim serbest konulara (özel günler, trendler, popüler kültür, iyi giden konuların yeni versiyonları,
iki haftada bir sınav konusu) ayrılır. Aynı gün iki videonun konusu birbirine benzemesin; iki takvim birlikte
düşünülür, aynı konu iki hafta içinde tekrar etmez. `calendar_b.csv` satırları da aynı sütunlara sahiptir.

## Adımlar
1. `config/calendar.csv` ve `config/calendar_b.csv` dosyalarından önümüzdeki 7 günün satırlarını oku (görevin çalıştığı günün ertesi gününden başlayarak).
   Takvimde olmayan gün için aşağıdaki "Haftalık düzen ve seriler" bölümüne göre tema seç ve o günün satırını
   `config/calendar.csv` dosyasına da ekle (takvime sadece yeni satır eklenebilir, var olan satırlar değiştirilmez).
   Yeni satırda `playlist_tr` / `playlist_en` (o videonun gireceği YouTube oynatma listesi; `quiz/engage.py` içindeki
   PLAYLISTS adlarından biri, ör. "81 İl Serisi" / "US States Series") ve `questions` (20 ya da 30) sütunlarını doldur.
   `config/channels.yaml` → `series_fallback` listesindeki seriler şimdilik "Temalı Test" olarak yazılır (o günün temasıyla).
2. Zaten var olan `sets/TARİH_DİL.json` dosyalarına dokunma (elle düzeltilmiş olabilir).
3. Her gün × her dil (tr, en) × her video (ana, ikinci) için bir set yaz: `sets/YYYY-AA-GG_tr.json`,
   `sets/YYYY-AA-GG_en.json`, `sets/YYYY-AA-GG_tr_b.json`, `sets/YYYY-AA-GG_en_b.json`.
   - Türk kanalı Türkçe, global kanal İngilizce. Global set Türkçe setin çevirisi DEĞİL, ayrı yazılır;
     ama aynı temayı işler (temalar farklıysa takvimdeki `en_theme` kullanılır).
4. Kurallar (çok önemli, içerik otomatik yayınlanıyor):
   - Sadece kalıcı, iyi belgelenmiş bilgiler. Zamanla değişen sayılar, rekorlar, "en yeni / şu anki" bilgiler, tartışmalı bilgiler YOK.
   - Her sorunun tek bir doğru cevabı olmalı; diğer üç şık makul ama açıkça yanlış.
   - `data/kliseler.txt` listesindeki klişeler ve `data/used_questions.jsonl` içindeki kullanılmış sorular tekrar edilmez.
   - Siyaset, din tartışması, saldırgan içerik yok. Türk kanalında milli ve dini konulara saygılı dil.
   - Uzunluk: soru ≤ 80 karakter, şık ≤ 26, açıklama (why) ≤ 85, bilgi kartı (fact) ≤ 105.
   - Az bilinen ad kuralı (26 Ara 2026, izleyici yorumu üzerine): Türk izleyicinin okulda farklı adla öğrendiği ya da yeni kabul edilen adlar şıkta tek başına kullanılmaz. Şıkta Türkiye'de en bilinen adı kullan (≤26 karaktere sığıyorsa diğerini parantezle ekle), diğer adı `why` açıklamasında ver. Örnek: şık "Antarktika Okyanusu", why "Güney Okyanusu olarak da bilinir; 2021'de 5. okyanus kabul edildi." Diğer örnekler: Myanmar (Burma), Eswatini (Svaziland), Çekya (Çek Cumhuriyeti), Türkiye'nin eski/yeni il-ilçe adları, yeni gezegen/cüce gezegen sınıflamaları. İngilizce setlerde de aynı mantık (ör. "Southern (Antarctic) Ocean").
   - Soru sayısı ve dağılım (28 Ara 2026, kullanıcı kararı; yeni yazılan tüm setler):
     - **Normal konular 30 soru:** 7 kolay + 7 orta + 7 zor + 7 uzman + 1 İMKANSIZ + 1 BONUS.
     - **81 İl, Ülkeler, Topluluklar ve ünlü serileri (Oyuncular, Sporcular, Şarkıcılar, Bilim İnsanları, Tarihî Şahsiyetler,
       Yazarlar ve Şairler) 18 soru:** 4 kolay + 4 orta + 4 zor + 2 uzman + 1 İMKANSIZ + 1 BONUS.
     - Sıra: kolaylar, ortalar, zorlar, uzmanlar, sonra İMKANSIZ, en sonda BONUS (`lvl`: easy/medium/hard/expert/impossible).
     - **İMKANSIZ:** ayrı bir soru, `"lvl": "impossible"`. Setin en zor sorusu olmalı (uzmanlardan da zor) ama yine de merak
       uyandırmalı; kanca açılışında gösterilir. `imkansiz_q` alanına gerek yok.
     - **BONUS:** `"bonus": true` ve `lvl` alanı 4 seviyeden RASTGELE biri (her gün farklı; o seviyenin zorluğunda yazılır).
       Puanı o seviyenin 2 katı. Videoda cevabı açıklanmaz; izleyici yorumlara yazar, sistem 2 gün sonra kanal yorumu olarak
       doğru cevabı (ve varsa `fact` bilgisini) paylaşır. Bu yüzden BONUS sorunun cevabı tartışmasız ve tek olmalı, güncel
       olaydan değişebilecek bir şey olmamalı; `fact` alanına cevabın kısa ve ilginç açıklamasını yaz (yorumda kullanılır).
     - İMKANSIZ ve BONUS soru: `thumb_q`, `reel_picks`, `carousel_picks`, `story_pick` olarak SEÇİLMEZ (sistem de Shorts/Reels'ten çıkarır).
     - İngilizce (EN) setler şimdilik eski düzende kalır (İMKANSIZ/BONUS yok; 30 soru 10/10/6/4, seri 20 soru 7/6/4/3).
     - 18 soruluk setlerde Q-Bot yorumu 4-6 soruda, bilgi kartı tam 3 tane; reel_picks/carousel_picks 0-17 arası.
   - (30 soruluk setlerde) Q-Bot yorumu sadece 5-8 soruda (bubble_ask ve/veya bubble_reveal), esprili ve o soruya özel. İlk ve son soruda olsun.
   - (30 soruluk setlerde) tam 4 soruda `fact` (bilgi kartı).
   - Görseller (kullanıcı isteği; 24 Ara: ALAKASIZ GÖRSEL KESİNLİKLE YOK): her soruya `img` alanı ekle: Vikipedi'de
     (İngilizce) kendi maddesi olan, 2-5 kelimelik, TEK ANLAMLI İngilizce arama ifadesi. **Fotoğraf cevap gelene kadar
     bulanık gizlenir; bu yüzden görsel doğrudan CEVABI ya da sorunun asıl konusunu göstermeli** (ör. Tulpar → "Tulpar
     Kazakhstan coat of arms"; Tepegöz → "Polyphemus cyclops"; Oğuz Kağan → "Oghuz Khagan monument Ashgabat";
     Gize piramitleri → "Great Pyramid of Giza"). YASAK: genel manzara/nesne kelimeleri ("Cloud", "Steppe", "Grassland",
     "Valley", "Tent", "Sky", "Door", "Old library"), başka bir şeyi de anlatan tek kelimeler ("Kurgan" = Rusya'da şehir!
     → "Kurgan burial mound"), harita/uydu görüntüsü (soru haritayla ilgili değilse). Kişi konulu sorularda kişinin
     kendisi değil, SORUDA ADI GEÇEN eserin/nesnenin kendisi (eserin el yazması, kitap kapağı olmayan tarihî nüsha,
     türbesi/anıtı) — insan görünen görsel seçme. YASAK (24 Ara, Kürk Mantolu Madonna → Berlin hatası): romanın geçtiği
     şehir, yazarın doğduğu/yaşadığı yer, olayın yaşandığı stadyum/kent, kurumun bulunduğu bina gibi DOLAYLI bağlantılar.
     Test: "Görsele bakan biri soruyla bağlantıyı açıklama olmadan kurar mı?" Hayırsa img YAZMA, soru görselsiz kalsın. Logo, film/dizi afişi, albüm kapağı isteme. Üretimde her görsel ayrıca yapay zekâyla
     "soruyla ilgili mi?" kontrolünden geçer; uymazsa o soruda konu (kapak) görseli kullanılır.
   - Kapak: sete `thumb_img` alanı ekle: kapakta merak uyandıracak, alışılmadık ama konuyla ilgili bir görselin
     İngilizce arama ifadesi (ör. dünya mutfakları için pizza değil "Mole poblano"; futbol için "Estadio Centenario").
     İnsan içeren görsel seçme.
   - KAPAK SİSTEMİ (v3, 27 Ara 2026; kullanıcı onaylı). Ünlü serileri (Oyuncular, Sporcular, Şarkıcılar, Bilim insanları,
     Tarihî şahsiyetler, Yazarlar) eskisi gibi isimli kapakla çıkar; DİĞER tüm setlere şu alanları yaz:
     * `thumb_style`: format. Hedef oran: "kart" ~%60 (varsayılan, çoğu set), "buyutec" ~%20 (fotoğrafı çok güçlü konular:
       yemek, yer, hayvan, eser), "vs" ~%15 (iki şeyi karşılaştıran bir soru varsa), "premium" ~%5 (özel günler, seri
       finalleri, belgesel tadında konular), "skor" (fotoğrafı olamayan setler: matematik, kelime, mantık).
     * `thumb_hook`: kapaktaki büyük başlık, 2 satır, satır başına ≤ 14 karakter (en fazla 20). Kategori adı DEĞİL, merak
       uyandıran bir kanca: ["BU SOSUN", "SIRRI NE?"], ["HARİTA SENİ", "KANDIRIYOR!"], ["HESAP MAKİNESİ", "YASAK!"].
       Kategori adı `thumb_top`'ta kalır (kapakta küçük üst satır olur). EN'de İngilizce yaz.
     * `thumb_q`: kapakta küçük kartta gösterilecek sorunun sırası (1'den). Soru KAPAK FOTOĞRAFIYLA İLGİLİ olmalı (en iyisi
       `img`'si `thumb_img` ile aynı olan soru), cevabı fotoğraftan anlaşılmamalı, şaşırtıcı/merak uyandırıcı olmalı (zor ya da
       uzman seviyesi tercih), soru metni ≤ 60 karakter, şıklar kısa (≤ 14 karakter). Örnek: mole poblano fotoğrafı +
       "Mole poblano sosundaki şaşırtıcı malzeme hangisidir?" (Çikolata/Bal/Yoğurt/Zeytin).
     * `thumb_sticker` (isteğe bağlı, haftada 3–4 sette): kırmızı clickbait etiketi, ≤ 26 karakter, ör. "ŞAŞIRACAKSIN!",
       "BUNU KİMSE TAHMİN ETMEZ!", "KOLAY MI SANDIN?". İddia içeriyorsa DOĞRU olmalı ("EN ZOR SORU!" yalnız kapak sorusu setin
       son/uzman sorusuysa). Uydurma yüzde/istatistik ("%97 bilemedi") YASAK.
     * VS için: `thumb_vs` (iki ad, ör. ["Fransa", "Rusya"]) ve `thumb_img2` (ikincinin fotoğrafı; iki görsel de o ülkenin/şeyin
       tanınır bir yapısı ya da nesnesi — bayrak/harita/kişi YASAK) ve `thumb_q` o karşılaştırma sorusu.
     * `thumb_kart: false` yalnız küçük soru kartı istenmiyorsa (premium'da çok sade bir kapak için).
     SEÇİM ÖLÇÜTÜ (kullanıcı, 27 Ara): kapak fotoğrafı ve kapak sorusu, setin EN İLGİ ÇEKİCİ ikilisi olmalı — telefonda bile
     çarpıcı ve net bir fotoğraf + şaşırtıcı bir soru. Setteki en ilginç soru buysa onun görselini kapak yap (`thumb_img` = o
     sorunun `img`'si, `thumb_q` = o soru). Fotoğraf ile soru MUTLAKA doğrudan ilişkili; alakasız/mantıksız görsel ASLA.
     `img_acik: true` (görsel onayı sırasında verilir): görsel cevabı ELE VERMİYORSA (sorunun konusunu gösteriyor ama cevap
     görselden çıkarılamıyor; ör. "2026 Dünya Kupası'nı kim kazandı?" → stadyum fotoğrafı) fotoğraf baştan net gösterilir. Görsel
     cevabı gösteriyor ya da ipucu veriyorsa (ör. "Kemal Sunal nerede doğdu?" → Galata Kulesi) alan yazılmaz, fotoğraf cevaba kadar
     bulanık kalır. Emin değilsen yazma (varsayılan: bulanık).
     Kapak görselleri her gün soru görselleriyle birlikte elle onaylanır (`thumb_img_onay: true`); onaysız kapak görseli tam ekran
     kullanılmaz, sistem onaylı soru fotoğrafına döner. Sistem kartta ok/halkayla ASLA şıkları göstermez.
5. Her seti yazdıktan sonra her cevabı ayrıca kontrol et (gerekirse web araması). Emin olmadığın soruyu değiştir.
6. Biçim denetimi: `python -m quiz.check_sets sets/....json` → hepsi ✓ olana kadar düzelt.
7. Commit ve push: `git add sets && git commit -m "Haftalık soru setleri ..." && git push`.

## Haftalık düzen ve seriler
**Sabit seri günleri (kullanıcı isteği, 24 Ara güncellemesi; ana video 20:00):** Pazartesi **Ünlüler** — bir hafta
Şarkıcılar, bir hafta Oyuncular (dönüşümlü; 28 Ara Oyuncular, 4 Oca Şarkıcılar, 11 Oca Oyuncular…) · Salı 81 İl ·
Çarşamba Ülkeler · Perşembe Sporcular · Cuma dönüşümlü seri (bir hafta Bilim İnsanları, bir hafta Tarihî Şahsiyetler,
bir hafta Yazarlar ve Şairler, sonra baştan) · **Cumartesi Karışık** (30 soru, serbest genel kültür konusu; seri yok) ·
**Pazar Futbol Günü** (20:00) ve **Spor Günü** (pazar 12:00).

**12:00 ikinci video = oyun formatları (kullanıcı isteği, 24 Ara):** Pazartesi 🎡 Harf Çarkı · Salı 🚩 Bayrak & Silüet ·
Çarşamba 🔢 Harf & Rakam · Perşembe 😀 Emojiyle Tahmin Et · Cuma 🧩 Mantık Günü (Farklı olanı bul / Doğru mu Yanlış mı) ·
Cumartesi 🔤 A'dan Z'ye · Pazar Spor Günü.
**İki haftalık dönüşüm (1. hafta formatları yayına oturduktan sonra):** her gün karakterini korur — Pazartesi Harf Çarkı ↔
Kelimeyi Tahmin Et (karışık harfler) · Salı Bayrak & Silüet ↔ Yakın Çekim · Çarşamba Harf & Rakam ↔ Göz & Renk Testi ·
Perşembe Emojiyle Tahmin Et ↔ İpucu Merdiveni · Cuma Mantık Günü ↔ Hangisi Daha…? · Cumartesi A'dan Z'ye (sabit).
Performansı düşük 1. hafta formatı, 2. hafta formatlarının en iyisiyle değiştirilebilir. **Bir formatın ekran şablonu hazır olana kadar** o gün 12:00 serbest konu olarak
devam eder (`channels.yaml` → `formats_ready` listesinde olmayan formatları takvime yazma). Topluluklar ve "Bu Ülkeleri
Duydun mu?" serileri format şablonları hazır oldukça Cumartesi 20:00 karışık videoya taşınır.
İsim sıraları `config/unluler.yaml`: tr_oyuncular/en_stars, tr_sporcular/en_athletes, tr_sarkicilar/en_music,
tr_bilim/en_minds, tr_tarih/en_history, tr_edebiyat/en_writers (takvimde kullanılmış isimleri atla). Tema adları:
"Oyuncular Serisi: X", "Sporcular Serisi: X", "Şarkıcılar Serisi: X", "Bilim İnsanları Serisi: X",
"Tarihî Şahsiyetler Serisi: X", "Yazarlar ve Şairler Serisi: X"; İngilizcede "Movie Stars Series", "Sports Legends
Series", "Music Legends Series", "Great Minds Series", "History Makers Series", "Great Writers Series". Hepsi 20 soru.
`thumb_style`: oyuncular "film", sporcular "spor:<dal>", şarkıcılar "muzik", bilim "bilim", tarih "tarih", yazarlar
"edebiyat". Şarkıcılarda şarkı sözü YOK (şarkı adı, albüm, yıl, kariyer olur). Tarihî şahsiyetlerde yakın dönem ve
yaşayan siyasetçiler YOK; tarihî olaylar tartışmalı yorum katmadan, kalıcı bilgilerle. Özel gün (bayram, yılbaşı, anma günü vb.) bir
seri gününe denk gelirse özel gün 20:00 ana videoya, o günün serisi 12:00 ikinci videoya (calendar_b.csv) kayar.
İkinci video (12:00) diğer günlerde serbest konudur.

Kanal verisine göre en iyi giden konular: Türk kültürü ve özel günler, mitoloji, karşılaştırma ("hangisi daha
büyük?"), atasözleri/deyimler, şehirler. En kötüleri: olimpiyatlar, hayvanlar, dağlar. Takvim boşsa bu düzeni izle:
- **81 İl Serisi** (haftada 1 gün, salı, kullanıcı isteği): plaka sırasıyla devam et. Son yazılan ilin plakasını takvimden/`sets/`ten bul,
  bir sonrakini yaz. Tema: "81 İl Serisi NN: İlAdı"; başlık: "İlAdı Testi: ... | 81 İl Serisi #NN".
  Sorular: ilin tarihi, coğrafyası, yemekleri, ünlü yapıları, ilçeleri, gelenekleri, ekonomisi (kalıcı bilgiler).
  İngilizce kanalda aynı günler **US States Series** (alfabetik sırayla bir sonraki eyalet).
- **Ülkeler Serisi** (haftada 1, kullanıcı isteği): `config/ulkeler.yaml` listesindeki ülkeler, listedeki
  ALFABETİK sırayla (tr listesi Türk kanalı, en listesi İngilizce kanal için). Listede olmayan ülkeyi seriye alma.
  Son yazılan ülkeyi takvimden bulup listedeki bir sonrakini yaz. Tema: "Ülkeler Serisi NN: ÜlkeAdı"; başlık
  "... | Ülkeler Serisi #NN". Ülkenin coğrafyası, tarihi, mutfağı, kültürü; güncel siyaset, savaş ve çatışma YOK.
- **Bu Ülkeleri Duydun mu?** (ayda 1): listede OLMAYAN küçük ve az bilinen ülkelerden 8-10 tanesi tek bölümde
  (her ülkeye 3-4 soru). Tema: "Bu Ülkeleri Duydun mu? #N: Dünyanın En Az Bilinen Ülkeleri"; İngilizcede
  "Have You Heard of These Countries? #N". Daha önceki bölümlerde işlenen ülkeleri tekrar etme.
- **Futbol Günü** (her pazar 20:00, 30 soru, kullanıcı isteği; eski "Takımlar Serisi"nin yerini aldı): Süper Lig
  ağırlıklı (yaklaşık %60), kalanı Premier League, La Liga, Serie A, Bundesliga, Şampiyonlar Ligi, milli takımlar.
  Her bölümün bir vurgusu olsun ve dönüşümlü gitsin: karışık Süper Lig · şampiyonlar ve efsaneler · "bu futbolcu hangi
  takımda oynadı/oynamadı" · milli takımlar ve turnuvalar · derbiler, stadyumlar, rekorlar. Soru tipleri: hangi
  takımda oynadı/oynamadı, şu sezonun şampiyonu kim, hangi yıl, hangi stadyum, gol krallığı, kupa sayıları.
  "Hangisi daha değerli" gibi zamanla değişen sorular SADECE tarih ve kaynakla sorulur (ör. "Transfermarkt'a göre
  Ağustos 2025'te hangisinin piyasa değeri daha yüksekti?") ve web'den doğrulanır; tarih/kaynak verilemiyorsa sorma.
  Aktif futbolcuların kulüp geçmişini "2026 sonuna kadar" diye tarihle. Rakip kulüplere laf atma, taraf tutma yok.
  Tema: "Futbol Günü #N: vurgu"; başlık "Futbol Testi #N: ... | Futbol Günü". İngilizcede "Football Sunday #N"
  (Premier League ağırlıklı). Oynatma listesi "Futbol Günü" / "Football Sunday".
- **Spor Günü** (her pazar 12:00, 30 soru): futbol dışındaki tüm spor dalları karışık ya da bir iki dal ağırlıklı
  (basketbol, voleybol, tenis, F1, güreş, halter, atletizm, yüzme, olimpiyatlar, Türk sporcuların başarıları).
  Tema: "Spor Günü #N: vurgu"; İngilizcede "Sports Sunday #N". Oynatma listesi "Spor Günü" / "Sports Sunday".
- **Topluluklar Serisi** (iki haftada 1): halklar ve topluluklar (ör. Yörükler, Türk dünyası halkları; İngilizcede
  Vikingler, Maya gibi). Sadece kültür, tarih, gelenek, dil, mutfak. Saygılı dil; siyaset, kalıp yargı, gruplar
  arası kıyas YOK.
- **Ünlüler Serisi** (oyuncular, haftada 1, pazartesi) ve **Sporcular Serisi** (haftada 1, perşembe) AYRI serilerdir
  (kullanıcı isteği). Sıra `config/unluler.yaml`: tr_unluler / tr_sporcular, en_stars / en_athletes (İngilizce
  kanalda "Movie Stars Series" ve "Sports Legends Series"). Türk kanalında yerli isimlerin arasına Türkiye'de de çok
  tanınan yabancı isimler serpiştirilmiştir. Sporcularda `stil` alanı `thumb_style` olarak yazılır, oyuncularda
  `thumb_style` "film". Liste biterse aynı ölçütlerle yeni isimler ekle.
  Türk kanalında öncelik Türk sinemasının, dizilerinin ve sporunun sevilen isimleri (Kemal Sunal, Naim
  Süleymanoğlu, Hidayet Türkoğlu, Arda Güler gibi); İngilizcede dünya çapında tanınan isimler. Sadece kariyer,
  eserler, başarılar, rekorlar (yaşayan kişilerde değişebilecek sayıları "... yılına kadar" gibi tarihleyerek ya da
  hiç sormadan). Özel hayat, ilişkiler, sağlık, dedikodu, siyasi görüşler, tartışmalı olaylar YOK; kişiyi küçük
  düşüren ya da alay eden soru/yorum YOK. Kişi fotoğrafı KULLANILMAZ: `img` ve `thumb_img` için kişinin kendisini
  değil, ilgili yer/nesneyi seç (stadyum, spor salonu, film şehri, şehir manzarası; afiş ve logo değil).
  Tema: "Ünlüler Serisi: İsim" ya da "Sporcular Serisi: İsim"; başlık "... | Ünlüler Serisi" / "... | Sporcular Serisi". Bu setlerde `thumb_top` sadece kişinin adı olsun
  (ör. "Kemal Sunal"), `thumb_style` oyuncular için "film", sporcular için "spor:<dal>" (dal şunlardan biri: futbol, basketbol,
  voleybol, tenis, güreş, halter, yüzme, atletizm, boks, f1). Kapakta o spora özel saha/zemin çizilir; bu
  listede olmayan bir dalın sporcusunu seçme; `thumb_badge` kısa bir merak
  cümlesi (ör. "SADECE GERÇEK HAYRANLAR 30/30"). Kapak otomatik olarak isim ağırlıklı düzende üretilir.
- Kalan günler: özel günler (bayramlar, anma günleri, yılbaşı vb.), trendler ve popüler kültür (dizi, müzik,
  oyun; sadece isim ve bilgi, şarkı sözü yok), iyi giden konuların yeni versiyonları. Sınav konuları (KPSS, ehliyet)
  en fazla iki haftada bir.

## Dosya biçimi
```json
{
 "screen_title": "COĞRAFYA TESTİ",
 "intro_bubble": "Bugün nehirlerde geziyoruz!",
 "section_bubbles": {"easy": "...", "medium": "...", "hard": "...", "expert": "..."},
 "score_labels": ["0-10 için", "11-20 için", "21-26 için", "27-30 için"],
 "youtube_title": "Coğrafya Testi: Nehirler, Göller ve Adalar 🌍",
 "youtube_intro": "1-2 cümle açıklama girişi",
 "tags": ["8-12 etiket"],
 "thumb_top": "COĞRAFYA",
 "thumb_badge": "NEHİRLER, GÖLLER, ADALAR",
 "thumb_img": "Amazon River aerial",
 "reel_caption": "Reel/Shorts açıklaması + 4 hashtag",
 "carousel_caption": "Carousel açıklaması + 4 hashtag",
 "questions": [
   {"q": "Soru?", "opts": ["A", "B", "C", "D"], "a": 2, "why": "Kısa açıklama.", "lvl": "easy", "img": "Seyhan River",
    "bubble_ask": "isteğe bağlı", "bubble_reveal": "isteğe bağlı", "fact": "isteğe bağlı"}
 ],
 "reel_picks": [7, 14, 21, 26],
 "carousel_picks": [3, 9, 15, 21, 27],
 "story_pick": 2
}
```
Not: Şıkların sırası ve doğru cevabın harfi üretim sırasında otomatik karıştırılır; `a` doğru şıkkın indeksidir (0-3).


## Yazı tipi uyumu (26 Ara 2026)
Videolardaki yazı tipi (Outfit) şu simgeleri içermez, ekranda □ kutusu çıkar: ⁰ ⁵ ⁶ ⁷ ⁸ ⁹, alt simgeler (₀…₉), √ π ∞ ≈ ≠ ≤ ≥ ⅓ ⅔.
Bunları kullanma; "2 üzeri 8", "karekök 144", "pi" gibi yaz (² ve ³, × ÷ − kullanılabilir). Sistem yine de otomatik çevirir.
