# POJINC API

POJINC, Groq üzerinde çalışan Qwen modeline OpenAI uyumlu sohbet API biçimiyle erişim sağlayan bir API geçididir.

## API anahtarı alma

1. POJINC servisinin Render dağıtımını aç.
2. Servis adresine git (ör. `https://pojinc-api.onrender.com`).
3. **Kayıt ol** bölümünden bir geliştirici hesabı oluştur.
4. Giriş yaptıktan sonra **API anahtarı oluştur** düğmesine bas.
5. Gösterilen `pja_...` anahtarını hemen güvenli bir yere kaydet. Anahtarın tamamı yalnızca oluşturulduğu anda gösterilir.

Anahtarını kimseyle paylaşma ve herkese açık kodlara ekleme. Mobil/web istemcilerinde mümkünse kendi güvenli backend'in üzerinden kullan.

## Hesap ve anahtar uç noktaları

- `POST /auth/register` — kullanıcı hesabı oluşturur.
- `POST /auth/login` — oturum açar.
- `POST /auth/logout` — oturumu kapatır.
- `GET /account` — oturum açmış kullanıcının hesabını ve anahtar listesini döndürür.
- `POST /account/keys` — yeni POJINC API anahtarı üretir. JSON gövdesi: `{"label":"Mobil uygulamam"}`.
- `DELETE /account/keys/{kid}` — yalnızca oturum sahibine ait anahtarı iptal eder.
- `GET /health` — sağlık kontrolü.
- `GET /v1/models` — kullanılabilir model listesi (API anahtarı gerekir).
- `POST /v1/chat/completions` — sohbet tamamlama (API anahtarı gerekir).
- `GET /docs` — etkileşimli API belgeleri.

API anahtarları veritabanında SHA-256 özetiyle saklanır; ham anahtar tekrar görüntülenmez.

## Sohbet isteği

```bash
curl -X POST "https://YOUR-RENDER-SERVICE.onrender.com/v1/chat/completions" \
  -H "Authorization: Bearer YOUR_POJINC_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "Merhaba POJINC"}
    ]
  }'
```

## Render yapılandırması

Render ortam değişkenleri:

- `POJINC_ADMIN_KEY`: yönetici uç noktası için güçlü gizli değer.
- `POJINC_SIGNING_SECRET`: oturum imzalama için en az 32 rastgele baytlık gizli değer.
- `UPSTREAM_API_KEY`: Groq sağlayıcı anahtarı.
- `UPSTREAM_BASE_URL`: varsayılan olarak `https://api.groq.com/openai/v1`.
- `UPSTREAM_MODEL`: Render yapılandırmasında seçilen model.
- `POJINC_DB_PATH`: SQLite veritabanı yolu (kalıcı disk kullanılıyorsa kalıcı disk konumu).

Gizli değerleri GitHub'a veya herkese açık dosyalara koyma.

## Yerel çalıştırma

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
