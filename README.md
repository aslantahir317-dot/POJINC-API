# POJINC API

POJINC, Groq üzerinde çalışan Qwen modeline OpenAI uyumlu sohbet API biçimiyle erişim sağlayan bağımsız bir API geçididir.

## Varsayılan model ayarları

- Sağlayıcı: Groq
- API adresi: `https://api.groq.com/openai/v1`
- Model: `qwen/qwen3.8-27b`

Model kimliği ve sağlayıcı ayarları Render yapılandırmasında tanımlıdır. Model erişimi, sağlayıcı hesabının kullanım limitlerine ve erişim koşullarına bağlıdır.

## Uç noktalar

- `GET /` — servis bilgisi
- `GET /health` — sağlık kontrolü
- `POST /admin/keys` — POJINC API anahtarı oluşturma
- `GET /v1/models` — bağlı model listesi
- `POST /v1/chat/completions` — sohbet tamamlama

## Render kurulumu

1. Bu depoyu Render'a bağla ve **New + Web Service** seç.
2. Render'ın `render.yaml` yapılandırmasını kullanmasına izin ver.
3. Environment bölümünde aşağıdaki iki gizli değeri oluştur:
   - `POJINC_ADMIN_KEY`: uzun, tahmin edilmesi zor yönetici parolası.
   - `POJINC_SIGNING_SECRET`: en az 32 rastgele baytlık gizli imzalama değeri.
4. `UPSTREAM_API_KEY` alanına Groq API anahtarını gir.

Gizli anahtarları GitHub'a veya herkese açık dosyalara koyma. API anahtarlarını sohbet mesajlarında paylaşma. Hesap ve API anahtarı işlemlerini uygun yaş ve hizmet koşullarına göre bir ebeveyn/vasinin yardımıyla yürüt.

## POJINC API anahtarı oluşturma

Dağıtım tamamlandıktan sonra kendi servis adresinle şu isteği gönder:

```bash
curl -X POST "https://YOUR-RENDER-SERVICE.onrender.com/admin/keys" \
  -H "X-Admin-Key: YOUR_POJINC_ADMIN_KEY"
```

Dönen `api_key` değerini hemen güvenli bir yere kaydet. Bu ilk sürümde anahtar sunucuda saklanmaz; imza ile doğrulanır. Tek tek anahtar iptali henüz desteklenmez. İmzalama sırrını değiştirirsen önceden oluşturulmuş bütün POJINC anahtarları geçersiz olur.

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

## Yerel çalıştırma

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

API belgeleri: `/docs`
