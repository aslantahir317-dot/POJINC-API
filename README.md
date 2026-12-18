# POJINC API

POJINC, OpenAI-compatible chat API formatını kullanan bağımsız bir API geçididir.

## Uç noktalar

- `GET /` — servis bilgisi
- `GET /health` — sağlık kontrolü
- `POST /admin/keys` — API anahtarı oluşturma
- `GET /v1/models` — bağlı model listesi
- `POST /v1/chat/completions` — sohbet tamamlama

## Render kurulumu

Bu depoyu Render'a bağlayıp **New + Web Service** ile dağıt. Render, `render.yaml` ayarlarını okuyabilir.

Aşağıdaki ortam değişkenlerini Render servisinin Environment bölümünde ayarla:

| Değişken | Açıklama |
|---|---|
| `POJINC_ADMIN_KEY` | Yönetici anahtarı; güçlü ve tahmin edilemez olmalı |
| `POJINC_SIGNING_SECRET` | API anahtarlarını imzalamak için gizli değer |
| `UPSTREAM_BASE_URL` | Model sağlayıcısının OpenAI-uyumlu temel URL'si; `/v1` dahil |
| `UPSTREAM_API_KEY` | Model sağlayıcısının gizli anahtarı |
| `UPSTREAM_MODEL` | Kullanılacak model kimliği |

Gizli anahtarları GitHub koduna yazma. Yalnızca Render Environment alanında sakla. Model sağlayıcısı henüz bağlanmadıysa `/health` çalışır; sohbet isteği `503` döndürür.

## API anahtarı oluşturma

Yönetici anahtarını güvenli bir yerde tut. Şu isteği gönder:

```bash
curl -X POST "https://YOUR-RENDER-SERVICE.onrender.com/admin/keys" \
  -H "X-Admin-Key: YOUR_POJINC_ADMIN_KEY"
```

Dönen `api_key` değerini hemen kopyala. Bu sürüm anahtarı sunucuda saklamaz; anahtar imza ile doğrulanır ve iptal/tek tek silme özelliği henüz yoktur. İmzalama sırrını değiştirirsen daha önce oluşturulan tüm anahtarlar geçersiz olur.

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

İstemci, OpenAI sohbet tamamlama biçiminde istek gönderir. POJINC isteği yapılandırdığın model sunucusuna iletir; model sağlayıcısı seçimi ve modelin kendisi ayrı yapılandırılır.

## Yerel çalıştırma

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

API belgeleri: `/docs`
