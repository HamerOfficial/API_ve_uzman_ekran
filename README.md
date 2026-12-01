# Montaj kalite inceleme

Belge ekibinin beklenen montaj değerlerini görüntü ekibinin gözlemleriyle karşılaştıran yerel bir uzman inceleme demosu. Örnek JSON dosyaları ve yapay olarak oluşturulmuş montaj görselleri kurgusaldır. Nihai kabul veya ret kararı kalite uzmanına aittir.

## Çalıştırma

Python **3.10+** ile repo dizininde tek komut yeterli. Harici paket gerekmez.

```sh
python app.py
```

Tarayıcıda [http://127.0.0.1:3000](http://127.0.0.1:3000) adresini açın. İlk açılışta **Hatalı örnek** iki çelişki gösterir: vida sayısı (4/3) ve etiket (B/A). Üstteki seçiciden **Doğru örnek** seçilince 4 vida ve B etiketi için sıfır çelişki gösterilir.

![Hatalı örnekte iki bulgu, işaretli montaj görseli ve belge kanıtları](docs/hatali-ornek.jpg)

Bulgudaki **Bulguyu onayla**, **Bulguyu reddet** veya **Değeri düzelt → Kaydet** işlemlerinden birini kullanın. Son seçim girdi çifti ve bulgu bazında `review_decisions.json` dosyasına kaydedilir ve yenilemeden sonra görünür. Düzeltme, kaynak gözlemi korur ve uzman değerini ayrı gösterir. Başka bir karar dosyası için `--reviews /yol/review_decisions.json` kullanın.

## Diğer ekiplerin çıktıları

Belge reposundaki `expected.json` ve görüntü reposundaki `observed.json` yollarını komutta belirtin:

```sh
python app.py --expected /yol/belge/expected.json --observed /yol/goruntu/observed.json
```

`observed.evidence.image` mutlak dosya yolu veya `observed.json` dosyasına göreli yol olabilir. Fotoğraf dosyasını bu konumda erişilebilir tutun. Şartname ve form kanıtı JSON içindeki alıntı ve konum bilgisiyle gösterilir. Ekran PDF veya CSV dosyası açmaz. `--port` ile varsayılan port değiştirilebilir.

## JSON sözleşmesi

| Girdi | Alanlar ve türler |
| --- | --- |
| `expected.json` | `product_code`, `revision`, `label`, `form_decision` boş olmayan metin. `screw_count` negatif olmayan tam sayı. |
| `expected.evidence` | `spec: {file, page, quote}` ve `form: {file, row, quote}`. `page` ve `row` pozitif tam sayı, `file` ve `quote` boş olmayan metin. |
| `observed.json` | `product_code` boş olmayan metin. `screw_count` negatif olmayan tam sayı veya `null`, `label` boş olmayan metin veya `null`, `uncertain` boolean. |
| `observed.evidence` | `image` boş olmayan dosya yolu, `screw_regions` bölge listesi (boş olabilir), `label_region` tek bölge veya `null`. Bölge biçimi `[x, y, genişlik, yükseklik]`. Sol üstten piksel cinsinden, konum negatif olamaz ve boyutlar pozitif tam sayıdır. |

Tablodaki alanlar zorunludur. Ürün kodu ve etiket karşılaştırması büyük/küçük harfe duyarlıdır. Bölge listesi görsel kanıttır, vida sayısı doğrudan `observed.screw_count` alanından alınır. Ürün kodları farklıysa işlem HTTP 400 ile durur. `uncertain: true` iki alanı da uzman incelemesine gönderir. Tekil `null` yalnız ilgili alanı incelemeye gönderir. Form kararı kaynağındaki değerle gösterilir.

## HTTP API

`POST /api/compare` uç noktasına `Content-Type: application/json` ile `{"expected": {...}, "observed": {...}}` gönderin. Yanıt iki tarafın değerlerini, kanıtları, form kararını, girdi çiftinin kimliğini ve `findings` dizisini içerir. Bir bulgu örneği:

```json
{
  "id": "screw_count",
  "status": "mismatch",
  "expected": 4,
  "observed": 3,
  "message": "Beklenen 4, gözlenen 3",
  "form_decision": "uygun"
}
```

Belirsiz bulgunun durumu `needs_review`, mesajı `Uzman incelemesi gerekli` olur. Tam eşleşmede `findings` boş dizidir.

```sh
python -c 'import json,pathlib; p=pathlib.Path("examples/hatali"); print(json.dumps({n:json.loads((p/(n+".json")).read_text(encoding="utf-8")) for n in ("expected","observed")}))' \
  | curl -sS -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:3000/api/compare
```

Ekran `GET /api/case?case=hatali` ile gözlemi ve kayıtlı işlemleri okur. `POST /api/review?case=hatali` gövdesinde `comparison_id`, `finding_id` ve `action` (`approve`, `reject`, `correct`) gerekir. `correct` için ayrıca `corrected_observed` gerekir. API veya ekran nihai ürün kararı üretmez.

## Test ve sınırlar

```sh
python -m unittest discover -s tests -v
```

Demo, tek ürün tipi ve iki karşılaştırma alanıyla sınırlıdır. Görüntü analizi ve belge çıkarımı diğer ekiplerin sorumluluğundadır. İnceleme dosyası tek çalışan sunucu süreci için tasarlanmıştır ve her bulgunun son işlemini tutar. Hesap, veritabanı veya üretim dağıtımı içermez. Varsayılan adres yalnız yerel erişim içindir.
