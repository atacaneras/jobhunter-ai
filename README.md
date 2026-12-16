# JobHunter AI

JobHunter AI, iş arayanların profilini/CV'sini yönetip farklı kaynaklardan toplanan ilanlarla eşleştiren, başvurularını takip eden açık kaynaklı bir web uygulamasıdır.

> Bu repo yerel geliştirme/kişisel kullanım için hazırlanmıştır. Gerçek API anahtarlarını **asla** repoya koymayın.

## Ne yapar?

- **Hesap / Giriş:** E-posta + şifre ile kayıt/giriş, e-posta doğrulama, şifre sıfırlama. (Opsiyonel) Google ile giriş.
- **Profil:** Hedef pozisyonlar, beceriler, konum/çalışma tercihi, deneyim/özet bilgileri.
- **CV:** CV yükleme ve (AI açıksa) CV analizi.
- **İlan toplama:** Birden fazla kaynaktan ilan çeker, normalize eder, mükerrerleri birleştirir, pasif/kırık ilanları işaretler.
- **Eşleştirme:** Profiline göre ilanları skorlar; neden uygun/ düşük olduğunu ve eksik becerileri gösterir.
- **İş arama:** Filtreleme, sıralama (en yeni / en yüksek eşleşme), sadece yeni ilanlar, ilan detayı, dış başvuru linki.
- **Kayıtlı aramalar & bildirimler:** Arama kaydetme, yeni ilan bildirimi (uygulama içi / e-posta), anlık veya günlük özet.
- **Başvuru takibi:** Kaydedildi / Başvuruldu / Mülakat / Teklif / Red durumları, not, takip/görüşme tarihi, durum geçmişi.
- **Ön yazı:** İlan + profile göre taslak ön yazı üretir (AI açıksa).
- **Admin paneli:** Kaynak durumu/tarama geçmişi, manuel tarama, bozuk link kontrolü, rapor yönetimi.

## Teknolojiler

| Katman | Teknoloji |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Frontend | React, TypeScript, Vite |
| Veritabanı | PostgreSQL 16 |
| Kuyruk / Zamanlama | Celery + Redis (worker + beat) |
| AI (opsiyonel) | Google Gemini API |
| E-posta (opsiyonel) | Brevo / Resend / SMTP (fallback: dev log) |
| Kimlik doğrulama | JWT (access/refresh) + opsiyonel Google OAuth (ID token) |
| Çalıştırma | Docker Compose |
| CI | GitHub Actions (migration check, backend tests, frontend build, Playwright e2e) |

## Mimari / Akış (kısaca)

1. **Collector** kaynak adaptörlerini çalıştırır (`backend/app/services/job_sources/`), ilanları ortak `Job` şemasına normalize edip DB'ye yazar.
2. **Matcher** kullanıcının profil sinyallerine (hedef rol, beceri, konum, çalışma şekli vb.) göre ilanları skorlar.
3. **Celery worker/beat** periyodik tarama, bozuk link kontrolü, bildirim ve takip hatırlatmalarını çalıştırır.
4. **Frontend** API üzerinden profil, ilan, eşleşme, başvuru ve bildirimleri gösterir.

## Hızlı başlangıç (Docker)

### Gereksinimler
- Docker Desktop (veya Docker Engine + Compose)

### Kurulum

1. Repoyu klonla:
   ```bash
   git clone https://github.com/<kullanici>/jobhunter-ai.git
   cd jobhunter-ai
   ```

2. Ortam dosyasını oluştur:
   ```bash
   cp .env.example .env
   ```
   (Windows PowerShell: `Copy-Item .env.example .env`)

3. `.env` içindeki değerleri doldur (aşağıdaki tabloya bak). **En azından** `SECRET_KEY` değerini uzun/rastgele bir değerle değiştir.

4. Uygulamayı başlat:
   ```bash
   docker compose up --build
   ```

5. Adresler:
   - Frontend: http://localhost:5173
   - API docs (Swagger): http://localhost:8000/docs
   - Sağlık kontrolü: http://localhost:8000/api/health

Durdurmak için: `docker compose down`  
DB dahil sıfırlamak için: `docker compose down -v`

## .env ayarları (nereden alınır?)

| Değişken | Zorunlu | Açıklama / Nereden alınır |
|---|---:|---|
| `SECRET_KEY` | Evet | JWT imzalama anahtarı. Uzun rastgele bir değer yazın. |
| `POSTGRES_*`, `DATABASE_URL`, `REDIS_URL` | Evet (varsayılan yeterli) | Docker içi yerel varsayılanlar çalışır. |
| `GEMINI_API_KEY` | Hayır (AI için gerekli) | [Google AI Studio](https://aistudio.google.com/apikey) → API key oluştur → buraya yapıştır. |
| `AI_PROVIDER` | Hayır | Varsayılan `gemini`. |
| `GEMINI_MODEL` | Hayır | Örn. `gemini-2.0-flash` (hesabınıza uygun modeli yazın). |
| `BREVO_API_KEY` | Hayır (e-posta için) | [Brevo](https://www.brevo.com/) ücretsiz hesap → SMTP & API / API Keys → key oluştur. Ücretsiz planda günde ~300 e-posta; alan adı zorunlu değil, **gönderici e-postasını doğrulaman** yeterli. |
| `EMAIL_FROM` | Brevo/Resend ile önerilir | Gönderici e-posta (Brevo’da doğruladığın adres). |
| `RESEND_API_KEY` | Hayır | [Resend](https://resend.com/) alternatifi; gerçek gönderim için alan adı doğrulaması gerekir. |
| `SMTP_*` | Hayır | Kendi SMTP sunucun varsa alternatif olarak doldur. |
| `GOOGLE_CLIENT_ID` | Hayır | [Google Cloud Console](https://console.cloud.google.com/) → proje oluştur → OAuth consent screen → Credentials → **OAuth 2.0 Client ID (Web application)** oluştur. Authorized JavaScript origins: `http://localhost:5173` (ve prod domain). Oluşan Client ID’yi yapıştır. |
| `VITE_GOOGLE_CLIENT_ID` | Hayır | Frontend için aynı Google Client ID değeri. |

### Anahtar yoksa ne olur?
- **AI anahtarı yoksa:** Uygulama çalışır; CV analizi / ön yazı üretimi AI gerektirir.
- **E-posta ayarı yoksa:** Doğrulama ve şifre sıfırlama kodları backend loguna yazılır (dev modu). Uygulamayı localde test etmek için yeterli.
- **Google ayarı yoksa:** Google butonu görünmez; normal e-posta/şifre girişi çalışır.

> Not: `.env` dosyası `.gitignore` içindedir; repoya commit edilmez. Paylaşmadan önce yine de kontrol edin.

## Uygulamayı kullanma

1. Kayıt ol / giriş yap (e-posta ayarı yoksa doğrulama kodu backend loglarında görünür).
2. **Profil** sekmesinden hedef rol, beceri ve tercihlerini doldur.
3. **İş İlanları** sekmesinde "İş ilanlarını yenile" ile kaynakları tara; "Profilime Göre Eşleştir" ile skorları gör.
4. İlan kartından kaydet / başvurdum / raporla / detay aç.
5. **Başvurularım** sekmesinden durum ve notlarını takip et.
6. Bildirim zilinden yeni ilan/takip bildirimlerini gör.

İlk admin kullanıcıyı DB üzerinden işaretleyebilirsin (örnek):
```bash
docker compose exec -T db psql -U jobhunter -d jobhunter -c "UPDATE users SET is_admin=true WHERE email='senin@mailin.com';"
```

## İş kaynakları

Aktif adaptörler (`backend/app/services/job_sources/`):

- **Arbeitnow** — global ilanlar (tam senkron).
- **RemoteOK** — remote ilanlar.
- **Himalayas** — remote ilanlar.
- **Jobicy** — remote ilanlar.
- **We Work Remotely** — RSS.
- **Remotive** — remote ilanlar.
- **Working Nomads** — remote ilanlar.
- **Ashby** — seçili şirket panoları.
- **Isbul.net** — Türkiye odaklı ilanlar (public agent API, key gerekmez).

Yeni kaynak eklemek için `JobSource.search` uygulayıp `get_sources()` içine kaydetmek yeterlidir.

## Testler

Backend testleri (ayrı test DB kullanır):

```bash
docker compose exec -T \
  -e TEST_DATABASE_URL=postgresql+psycopg://jobhunter:jobhunter_dev@db:5432/jobhunter_test \
  backend pytest -q
```

Frontend build:
```bash
cd frontend && npm ci && npm run build
```

CI (`.github/workflows/ci.yml`): migration check + backend tests + frontend build + Playwright e2e.

## Veritabanı migration (Alembic)

Migration dosyaları: `backend/alembic/`.

Mevcut (Alembic öncesi) bir DB'yi ilk kez işaretlemek için:
```bash
docker compose exec -T backend alembic stamp head
```

Yeni/güncel DB:
```bash
docker compose exec -T backend alembic upgrade head
```

Model değişince:
```bash
docker compose exec -T backend alembic revision --autogenerate -m "aciklama"
docker compose exec -T backend alembic upgrade head
```

## Proje yapısı

```text
backend/
  app/api/routes/        # FastAPI route'ları (auth, jobs, applications, admin, ...)
  app/models/            # SQLAlchemy modelleri
  app/schemas/           # Pydantic şemaları
  app/services/          # collector, matcher, mail, cv, ai
  app/services/job_sources/  # kaynak adaptörleri
  app/tasks/             # Celery görevleri
  alembic/               # migration'lar
frontend/
  src/components/        # UI bileşenleri
  src/api.ts             # API istemcisi
  src/types.ts           # tipler
docker-compose.yml       # yerel geliştirme
docker-compose.prod.yml  # prod override (Caddy/HTTPS)
```

## Güvenlik notları

- `.env` içindeki anahtarları paylaşmayın / commit etmeyin.
- `SECRET_KEY` üretimde mutlaka güçlü ve gizli olmalı.
- Google OAuth test modundayken sadece test kullanıcıları giriş yapabilir.
- Dış ilan sitelerine yapılan isteklerde kaynakların şartlarına uyun; rate limit/fail durumları normaldir.

## Lisans

Lisans eklenmemiştir (varsayılan: tüm hakları saklıdır). Açık kaynak olarak paylaşacaksanız bir lisans dosyası (örn. MIT) ekleyin.
