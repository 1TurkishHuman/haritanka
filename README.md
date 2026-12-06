# Haritanka

**Yapay zekâ destekli Türkiye haritası öğrenme oyunu**

![React](https://img.shields.io/badge/React-TypeScript-087EA4?logo=react&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Durum](https://img.shields.io/badge/Durum-Geliştirme%20aşamasında-orange)

## Proje hakkında

Haritanka, Türkiye'nin 81 ilinin coğrafi konumlarını etkileşimli haritalar ve oyunlaştırma yoluyla öğretmeyi amaçlayan web tabanlı bir eğitim projesidir. Coğrafya bilgisini geliştirmek isteyen farklı bilgi düzeylerinden kullanıcılara yöneliktir.

Projenin amacı, yalnızca doğru ve yanlış cevapları ölçmek değil, kullanıcının öğrenme sürecine uyum sağlayan bir deneyim oluşturmaktır. Performans takibi, uyarlanabilir görev seçimi ve coğrafi bilgi kaynaklarına dayalı yapay zekâ ipuçları bu yaklaşımın temelini oluşturur.

> **Geliştirme durumu:** Temel oyun mekanikleri ve backend altyapısı çalışmaktadır. Dil modeli entegrasyonu ve gelişmiş yapay zekâ bileşenleri henüz tamamlanmamıştır. Proje canlı kullanım için hazır bir ürün değildir.

## Mevcut özellikler

- Türkiye'nin 81 ilini kapsayan etkileşimli SVG haritası.
- Haritada tıkla-bul ve sürükle-bırak oyun modları.
- Atlas ekranında mülki, bölge, fiziki ve dilsiz harita katmanları.
- Kullanıcı profili ve dört başlangıç bilgi düzeyi: Yeni Kaşif, Gezgin, Seyyah, Piri Reis.
- Üç oyun zorluğu ve performansa göre kural tabanlı görev seçimi.
- Doğru/yanlış cevap, XP, rozet, ilerleme ve karıştırılan illerin takibi.
- Coğrafi bilgi kartları ve yerel, şablon tabanlı ipuçları.

Oyun cevapları dil modeliyle değil, backend'de il kimlikleri üzerinden deterministik olarak doğrulanır.

## Teknik mimari

```mermaid
flowchart TD
    U[Oyuncu] <--> F[React ve TypeScript]
    F <--> B[FastAPI]
    B <--> G[Oyun motoru ve adaptasyon]
    G <--> D[(PostgreSQL + pgvector)]
    B <--> R[Bilgi getirme / RAG]
    R <--> D
    R -. Planlanan .-> E[Multilingual E5 Small]
    R -. Planlanan .-> L[Bulut LLM - DeepSeek Flash adayı]
    G -. Planlanan .-> K[Knowledge Tracing ve öğrenme ajanı]
```

Kesikli bağlantılar hedeflenen AI bileşenlerini göstermektedir; henüz tamamlanmış entegrasyonlar değildir.

| Katman | Teknoloji | Amaç |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite, CSS, SVG | Etkileşimli harita ve oyun arayüzü |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy | API, oyun kuralları ve veri yönetimi |
| Veritabanı | PostgreSQL 16, pgvector | Coğrafi bilgiler, performans ve vektör arama |
| Embedding | PyTorch, Sentence Transformers, Multilingual E5 Small | Planlanan anlamsal arama |
| LLM | DeepSeek Flash (aday), httpx | Planlanan kaynak destekli ipucu üretimi |
| Çalıştırma | Docker Compose, Nginx | Tutarlı geliştirme ortamı ve API proxy |

## Yapay zekâ yaklaşımı

### RAG ve embedding

Mevcut bilgi getirme sistemi hashing tabanlı 384 boyutlu vektörler, pgvector benzerlik skorları ve anahtar kelime eşleşmelerinden yararlanır. İlgili bilgi kartlarını seçerek LLM için bağlam hazırlayacak altyapı mevcuttur.

Türkçe anlamsal aramayı geliştirmek için `intfloat/multilingual-e5-small` modeli seçilmiştir. Model 384 boyutlu vektör üretir. PyTorch ve Sentence Transformers kurulmuştur; E5 entegrasyonu ve mevcut 243 kartın yeniden vektörleştirilmesi henüz tamamlanmamıştır.

### Dil modeli

Backend, OpenAI uyumlu HTTP API'leriyle bağlantı kurabilecek şekilde yapılandırılmıştır. DeepSeek Flash, maliyet ve API uyumluluğu nedeniyle aday modeldir. Sağlayıcı koşulları, Türkçe performansı ve gerçek maliyet henüz doğrulanmamıştır.

LLM varsayılan olarak kapalıdır. Mevcut ipuçları yerel, kural ve şablon tabanlı yanıt mekanizmasıyla üretilebilir; bunlar canlı LLM çıktısı değildir.

### Uyarlanabilir öğrenme

Mevcut sistem kullanıcı bilgi düzeyini ve oyun performansını dikkate alarak zorluk ve görev seçimini kurallarla uyarlamaktadır. İl bazında öğrenme düzeyini izleyen Knowledge Tracing ve kişiye özel tekrar görevleri belirleyen öğrenme ajanı planlanmaktadır.

## Kurulum ve çalıştırma

### Gereksinimler

- Docker Desktop veya Docker Engine ve Docker Compose v2
- İlk imaj derlemesi için internet bağlantısı
- Frontend'i Docker dışında geliştirmek için Node.js 20+ ve npm

### Docker ile başlatma

Projenin ana dizininde, PowerShell üzerinden:

```powershell
# Yalnızca .env dosyası henüz yoksa oluşturun.
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

docker compose up -d --build
docker compose ps
```

Yerel geliştirme için `.env` içinde `FRONTEND_PORT=8080`, `BACKEND_PORT=8001`, `ENVIRONMENT=development` ve `LLM_ENABLED=false` kullanılır. Compose'un kendi varsayılan backend portu 8000 olduğundan, aşağıdaki adresler 8001 ayarına göre verilmiştir.

| Adres | Açıklama |
| --- | --- |
| http://localhost:8080 | Docker üzerinden oyun arayüzü |
| http://localhost:8001/api/v1/health | API, veritabanı ve pgvector durumu |
| http://localhost:8001/docs | Swagger API dokümantasyonu |

İlk başlangıçta `SEED_DATA=true` olduğunda coğrafi veriler yüklenir. İlk Docker derlemesi, AI kütüphaneleri nedeniyle daha uzun sürebilir.

### Frontend'i ayrı geliştirme ortamında çalıştırma

```powershell
docker compose up -d db backend
cd frontend
npm ci
npm run dev
```

`frontend/.env` içinde yerel API adresi:

```dotenv
VITE_API_BASE_URL=http://localhost:8001/api/v1
```

Vite'ın terminalde gösterdiği adresi açın (genellikle `http://localhost:5173`). Farklı port kullanılırsa backend CORS ayarının da uyumlu olması gerekir.

### Servisleri durdurma ve günlükler

```powershell
docker compose logs --tail=80 backend
docker compose down
```

`docker compose down` veritabanı hacmini korur. `-v` seçeneği kalıcı verileri silebileceği için normal durdurma işleminde kullanılmamalıdır.

## Proje yapısı

```text
haritanka/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── models.py
│       ├── schemas.py
│       ├── seed_data.py
│       ├── routers/       # Oyun, AI ve kullanıcı API uçları
│       └── services/      # Oyun kuralları, adaptasyon, RAG, embedding
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    └── src/
        ├── api/
        ├── components/
        ├── context/
        ├── data/
        └── pages/
```

## Geliştirme yol haritası

- [x] Temel harita ve oyun mekanikleri
- [x] PostgreSQL ve pgvector altyapısı
- [x] Bilgi düzeyi seçimi ve performans takibi
- [x] Kural tabanlı uyarlanabilir görev seçimi
- [ ] E5 embedding entegrasyonu ve bilgi kartlarının yeniden vektörleştirilmesi
- [ ] RAG kaynak uyumu ve doğruluk testleri
- [ ] Kişiselleştirilmiş, kademeli AI ipuçları ve bulut LLM entegrasyonu
- [ ] Knowledge Tracing ve öğrenme ajanı
- [ ] Oyun ekranı ve kullanıcı deneyimi iyileştirmeleri
- [ ] Kullanıcı, güvenlik ve performans testleri

## Test ve doğrulama

Yerel Docker ortamında PostgreSQL bağlantısı, aktif pgvector, 81 il ve 243 bilgi kartı kontrol edilmiştir. TypeScript tip kontrolü, profil oluşturma ve temel oyun modları geliştirme sürecinde denenmiştir.

Planlanan değerlendirmeler; işlevsel ve entegrasyon testleri, RAG kaynak uyumu, AI ipuçlarının coğrafi doğruluğu, API yanıt süresi ve öğrenme performansını kapsar. AI ipuçlarında en az %95 coğrafi doğruluk bir başarı hedefidir; henüz ölçülmüş bir sonuç değildir.

## Güvenlik ve mevcut sınırlılıklar

- Gerçek `.env` dosyaları, API anahtarları ve yerel model dosyaları sürüm kontrolüne eklenmemelidir. `.env.example` yalnızca örnek ayarlar içermelidir.
- Mevcut prototipte kapsamlı kullanıcı kimlik doğrulaması ve yetkilendirme bulunmamaktadır. Canlıya geçmeden önce erişim kontrolü, veri koruma ve uygulama güvenliği geliştirilmelidir.
- AI isteklerinde temel hız sınırlama ve yanıt kontrol mekanizmaları bulunmaktadır; bunlar yanlış bilgi veya kötüye kullanımı tamamen engelleme garantisi vermez.
- Sistem şu anda Türkçe ve Türkiye coğrafyasıyla sınırlıdır. Kapsamlı kullanıcı, yük ve canlı ortam güvenlik testleri tamamlanmamıştır.

Geliştirme sürecinde yapay zekâ araçlarından mimari planlama, kod geliştirme, arayüz tasarımı, hata ayıklama ve dokümantasyon için yararlanılmıştır.

## Veri kaynakları ve lisans

Veri seti 81 ile ait koordinatlar, komşuluk ilişkileri, coğrafi, ekonomik, kültürel ve turistik bilgiler ile 243 bilgi kartından oluşmaktadır. İl sınırları için mevcut proje dokümantasyonunda [cihadturhan/tr-geojson](https://github.com/cihadturhan/tr-geojson) kaynak gösterilmektedir. Harita eğitim amaçlıdır ve resmî idari sınır belgesi değildir.

Coğrafi içeriklerin doğruluğu, veri kaynaklarının kullanım hakları ve üçüncü taraf bileşenlerin lisansları ayrıca doğrulanmalıdır. Harita verisinin yeniden dağıtım izni henüz kesinleştirilmemiştir. Proje için ayrı bir açık kaynak lisansı bu aşamada belirlenmemiştir.
