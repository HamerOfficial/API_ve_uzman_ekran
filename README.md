# Montaj kalite inceleme

Belge ekibinin beklenen montaj değerlerini görüntü ekibinin gözlemleriyle karşılaştıran yerel bir uzman inceleme demosu. Örnek JSON dosyaları ve montaj görselleri sentetik demo verileridir. Nihai kabul veya ret kararı kalite uzmanına aittir.

## Çalıştırma

Python **3.10+** ile repo dizininde tek komut yeterli. Harici paket gerekmez.

```sh
python app.py
```

Tarayıcıda [http://127.0.0.1:3000](http://127.0.0.1:3000) adresini açın. İlk açılışta **Hatalı örnek** iki çelişki gösterir: vida sayısı (4/3) ve etiket (B/A). Üstteki seçiciden **Doğru örnek** seçilince 4 vida ve B etiketi için sıfır çelişki gösterilir.

![Hatalı örnekte iki bulgu, işaretli montaj görseli ve belge kanıtları](docs/hatali-ornek.jpg)

Bulgudaki **Bulguyu onayla**, **Bulguyu reddet** veya **Değeri düzelt → Kaydet** işlemlerinden birini kullanın. Son seçim girdi çifti ve bulgu bazında `review_decisions.json` dosyasına kaydedilir ve yenilemeden sonra görünür. Düzeltme, kaynak gözlemi korur ve uzman değerini ayrı gösterir. Başka bir karar dosyası için `--reviews /yol/review_decisions.json` kullanın.

## Görüntü işleme reposuyla birlikte çalıştırma

İki repoyu aynı üst dizine klonlayın. Komutlar, görüntü ekibinin repoya koyduğu JSON ve PNG dosyalarını doğrudan kullanır. Python 3.10+, Git ve bir tarayıcı yeterlidir.

### Bash

```sh
git clone https://github.com/HamerOfficial/API_ve_uzman_ekran.git
git clone https://github.com/mert-bayram/demo01-image-processing-inspector.git
cd API_ve_uzman_ekran

python app.py --expected examples/hatali/expected.json \
  --observed ../demo01-image-processing-inspector/results/observed_faulty.json \
  --image-root ../demo01-image-processing-inspector/examples
```

[Uzman ekranını](http://127.0.0.1:3000) açın. İki çelişki ve işaretli `faulty.png` görseli görünür. Doğru örnek için çalışan sunucuyu `Ctrl+C` ile durdurup aynı dizinde şu komutu çalıştırın:

```sh
python app.py --expected examples/dogru/expected.json \
  --observed ../demo01-image-processing-inspector/results/observed_good.json \
  --image-root ../demo01-image-processing-inspector/examples
```

### Windows PowerShell

```powershell
git clone https://github.com/HamerOfficial/API_ve_uzman_ekran.git
git clone https://github.com/mert-bayram/demo01-image-processing-inspector.git
Set-Location .\API_ve_uzman_ekran

py -3 app.py --expected .\examples\hatali\expected.json --observed ..\demo01-image-processing-inspector\results\observed_faulty.json --image-root ..\demo01-image-processing-inspector\examples
```

Hatalı örneği [aynı yerel adreste](http://127.0.0.1:3000) açın. Ardından sunucuyu `Ctrl+C` ile durdurup doğru örneği çalıştırın:

```powershell
py -3 app.py --expected .\examples\dogru\expected.json --observed ..\demo01-image-processing-inspector\results\observed_good.json --image-root ..\demo01-image-processing-inspector\examples
```

Doğru örnekte ekran sıfır çelişki ve işaretli `good.png` görseli gösterir. Her iki örnekte `GET /api/image` HTTP 200 döndürür. Gerekirse `--port` ile varsayılan portu değiştirin.

Aşağıdaki ekran görüntüsü, görüntü işleme reposunun değiştirilmemiş `observed_faulty.json` çıktısı ve sentetik `faulty.png` görseliyle alınmıştır. [Görüntü işleme reposu](https://github.com/mert-bayram/demo01-image-processing-inspector)

![Entegrasyon ekranında faulty.png, işaretli kanıt bölgeleri ve iki çelişki](docs/goruntu-entegrasyonu-hatali.png)

### Kendi dosyalarınızı kullanma

Belge reposundaki `expected.json` ve görüntü reposundaki `observed.json` yollarını komutta belirtin:

```sh
python app.py --expected /yol/belge/expected.json --observed /yol/goruntu/observed.json
```

Varsayılan olarak göreli `observed.evidence.image` yolu, gözlem JSON’unun bulunduğu dizinden çözülür. `--image-root` verilirse göreli yol yalnızca belirtilen dizinden çözülür. Örneğin `results/observed_faulty.json` içindeki `faulty.png`, üstteki komutla `examples/faulty.png` olarak bulunur. Mutlak görsel yolları doğrudan kullanılır. Görsel bulunamazsa görsel uç noktası HTTP 404 döndürür.

Backend PDF veya CSV dosyalarını doğrudan okumaz. Uzman ekranı belge ekibinin JSON’a çıkardığı kaynak alıntılarını, dosya adını ve sayfa veya satır numarasını gösterir.

## JSON sözleşmesi

| Girdi | Alanlar ve türler |
| --- | --- |
| `expected.json` | `product_code` boş olmayan metin. `revision`, `label`, `form_decision` boş olmayan metin veya `null`. `screw_count` negatif olmayan tam sayı veya `null`. |
| `expected.evidence` | `spec: {file, page, quote}` ve `form: {file, row, quote}`. `page` ve `row` pozitif tam sayı, `file` ve `quote` boş olmayan metin. |
| `observed.json` | `product_code` boş olmayan metin. `screw_count` negatif olmayan tam sayı veya `null`, `label` boş olmayan metin veya `null`, `uncertain` boolean. |
| `observed.evidence` | `image` boş olmayan dosya yolu, `screw_regions` bölge listesi (boş olabilir), `label_region` tek bölge veya `null`. Bölge biçimi `[x, y, genişlik, yükseklik]`. Sol üstten piksel cinsinden, konum negatif olamaz ve boyutlar pozitif tam sayıdır. |

Tablodaki anahtarlar zorunludur. Ürün kodu ve etiket karşılaştırması büyük/küçük harfe duyarlıdır. Ürün kodu eksik, `null`, boş veya diğer koddan farklıysa işlem HTTP 400 ile durur. Vida sayısı `observed.screw_count` alanından alınır. Bölge listesi, ekranda görsel kanıtı işaretlemek için kullanılır.

Beklenen veya gözlenen vida sayısı ya da etiket `null` ise ilgili bulgu **Uzman incelemesi gerekli** olarak gösterilir. Diğer alan karşılaştırılmaya devam eder. `uncertain: true` iki alanı da uzman incelemesine gönderir. `revision: null` olduğunda ekran **Revizyon bilinmiyor** gösterir. `form_decision: null` olduğunda kontrol formunda ve bulgu kartlarında **Belirtilmemiş** görünür. Revizyon ve form kararı bulgu türünü veya sayısını etkilemez. API bu alanları `null` olarak korur.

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

İki gerçek repo çıktısını da test etmek için yukarıdaki yan yana klon düzeninde şu komutu çalıştırın:

```sh
IMAGE_INSPECTOR_REPO=../demo01-image-processing-inspector python -m unittest discover -s tests -v
```

```powershell
$env:IMAGE_INSPECTOR_REPO = '..\demo01-image-processing-inspector'
py -3 -m unittest discover -s tests -v
```

Entegrasyon testi, iki örneğin bulgu sayılarını, görsel yanıtının HTTP durumunu ve dönen PNG’nin kaynak dosyayla birebir eşleşmesini doğrular. Değişken verilmezse yalnız harici repo testi atlanır.

Demo, tek ürün tipi ve iki karşılaştırma alanıyla sınırlıdır. Görüntü analizi ve belge çıkarımı diğer ekiplerin sorumluluğundadır. İnceleme dosyası tek çalışan sunucu süreci için tasarlanmıştır ve her bulgunun son işlemini tutar. Hesap, veritabanı veya üretim dağıtımı içermez. Varsayılan adres yalnız yerel erişim içindir.
