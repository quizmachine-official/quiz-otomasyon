# Quiz Otomasyon

Quiz Makinesi (TR) ve Quiz Machine (EN) kanalları için her gün kendi kendine çalışan içerik sistemi:
soru yazma → doğrulama → video, Shorts/Reel, story, carousel üretimi → YouTube ve Instagram'da paylaşım.

- Kurulum: [docs/KURULUM.md](docs/KURULUM.md)
- Ayarlar: `config/channels.yaml`, takvim: `config/calendar.csv`, sabit metinler: `config/strings.yaml`
- Kod: `quiz/` (üretim), `quiz/render/` (video şablonları), `quiz/publish/` (paylaşım)
- Zamanlama: `.github/workflows/`

Yerelde yapay zekasız deneme:
```
pip install -r requirements.txt
python -m quiz.build_day --date 2026-12-15 --offline-set data/ornek_set_tr.json --langs tr --no-record
```
