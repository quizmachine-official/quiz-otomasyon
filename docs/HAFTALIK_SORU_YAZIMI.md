# Haftalık soru yazımı (Claude zamanlanmış görevi için talimat)

Bu dosya, her hafta çalışan Claude görevinin uyguladığı talimattır. Görev, önümüzdeki 7 günün
soru setlerini iki dilde yazar ve `sets/` klasörüne kaydeder. Günlük üretim (GitHub Actions) bu dosyaları kullanır.

## Adımlar
1. `config/calendar.csv` dosyasından önümüzdeki 7 günün satırlarını oku (görevin çalıştığı günün ertesi gününden başlayarak).
   Takvimde olmayan gün için `quiz/build_day.py` içindeki `AUTO_THEMES` listesinden, son 30 günde kullanılmamış bir tema seç.
   `config/channels.yaml` → `series_fallback` listesindeki seriler şimdilik "Temalı Test" olarak yazılır (o günün temasıyla).
2. Zaten var olan `sets/TARİH_DİL.json` dosyalarına dokunma (elle düzeltilmiş olabilir).
3. Her gün × her dil (tr, en) için bir set yaz: `sets/YYYY-AA-GG_tr.json` ve `sets/YYYY-AA-GG_en.json`.
   - Türk kanalı Türkçe, global kanal İngilizce. Global set Türkçe setin çevirisi DEĞİL, ayrı yazılır;
     ama aynı temayı işler (temalar farklıysa takvimdeki `en_theme` kullanılır).
4. Kurallar (çok önemli, içerik otomatik yayınlanıyor):
   - Sadece kalıcı, iyi belgelenmiş bilgiler. Zamanla değişen sayılar, rekorlar, "en yeni / şu anki" bilgiler, tartışmalı bilgiler YOK.
   - Her sorunun tek bir doğru cevabı olmalı; diğer üç şık makul ama açıkça yanlış.
   - `data/kliseler.txt` listesindeki klişeler ve `data/used_questions.jsonl` içindeki kullanılmış sorular tekrar edilmez.
   - Siyaset, din tartışması, saldırgan içerik yok. Türk kanalında milli ve dini konulara saygılı dil.
   - Uzunluk: soru ≤ 80 karakter, şık ≤ 26, açıklama (why) ≤ 85, bilgi kartı (fact) ≤ 105.
   - 30 soru: 10 kolay, 10 orta, 6 zor, 4 uzman, bu sırayla (`lvl`: easy/medium/hard/expert).
   - Q-Bot yorumu sadece 5-8 soruda (bubble_ask ve/veya bubble_reveal), esprili ve o soruya özel. İlk ve son soruda olsun.
   - Tam 4 soruda `fact` (bilgi kartı).
5. Her seti yazdıktan sonra her cevabı ayrıca kontrol et (gerekirse web araması). Emin olmadığın soruyu değiştir.
6. Biçim denetimi: `python -m quiz.check_sets sets/....json` → hepsi ✓ olana kadar düzelt.
7. Commit ve push: `git add sets && git commit -m "Haftalık soru setleri ..." && git push`.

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
 "reel_caption": "Reel/Shorts açıklaması + 4 hashtag",
 "carousel_caption": "Carousel açıklaması + 4 hashtag",
 "questions": [
   {"q": "Soru?", "opts": ["A", "B", "C", "D"], "a": 2, "why": "Kısa açıklama.", "lvl": "easy",
    "bubble_ask": "isteğe bağlı", "bubble_reveal": "isteğe bağlı", "fact": "isteğe bağlı"}
 ],
 "reel_picks": [7, 14, 21, 26],
 "carousel_picks": [3, 9, 15, 21, 27],
 "story_pick": 2
}
```
Not: Şıkların sırası ve doğru cevabın harfi üretim sırasında otomatik karıştırılır; `a` doğru şıkkın indeksidir (0-3).
