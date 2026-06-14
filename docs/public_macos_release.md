# Public macOS Release ve Güncelleme Süreci

Bu proje kaynak kodu private `CompositeOptimizer` reposunda tutar ve yalnızca
oluşturulmuş uygulama paketlerini public `CompositeOptimizer-downloads` reposuna
yayınlar.

## Mevcut Yapı

- Private kaynak repo: `yavuzyigitmuhammetali/CompositeOptimizer`
- Public dağıtım repo: `yavuzyigitmuhammetali/CompositeOptimizer-downloads`
- Public indirme sayfası:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
- Public update manifest:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/macos-arm64.json`
- Aktif platform: `macos-arm64`
- İlk updater destekli sürüm: `v1.0.1`

Public repo kaynak kod içermez. Sadece GitHub Release ZIP dosyaları, update
manifestleri, `versions.json`, `index.html` ve README gibi dağıtım dosyaları
bulunur.

## Bir Defalık Kurulum

Bu adımlar bir kez yapılır:

1. Public `CompositeOptimizer-downloads` reposu oluşturulur.
2. Private `CompositeOptimizer` reposunda Actions secret olarak
   `DOWNLOADS_REPO_TOKEN` eklenir.
3. Bu token sadece `CompositeOptimizer-downloads` reposuna erişir ve repository
   contents için read/write yetkisi alır.
4. Public repo için GitHub Pages `gh-pages` branch ve `/ (root)` klasöründen
   yayınlanır.

Bu kurulum tamamlandıktan sonra release yayınlama işi tag tabanlı GitHub Actions
akışı ile yapılır.

## Branch Modeli

- `main`: Günlük geliştirme ve dökümantasyon branch'i.
- `prod`: Yayına çıkacak commitlerin toplandığı release branch'i.
- `v*` tagleri: Public release'i gerçekten başlatan işaretler.

`prod` branch'i son yayın akışının temelidir. Yeni sürüm yayınlamadan önce
istenen değişiklikler `main`den `prod`a alınır, sonra `prod` üzerindeki commit
taglenir.

## Yeni Sürüm Yayınlama

Örnek sürüm: `1.0.2`

1. Sürüm numarasını güncelle:
   - `sst/version.py` içindeki `APP_VERSION`
   - `pyproject.toml` içindeki `[project].version`
2. Gerekli kod/dokümantasyon değişikliklerini `main` branch'inde commit et.
3. Testleri çalıştır:

   ```bash
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
   .venv/bin/ruff check .
   .venv/bin/ruff format --check .
   ```

4. `main`deki yayınlanacak commitleri `prod`a al. Tercih edilen yol PR'dır:
   `main -> prod`.
5. PR `prod` hedefliyorsa `macOS release` workflow'u build/test/artifact
   doğrulaması yapar.
6. `prod` güncel ve doğrulanmışsa tag oluştur:

   ```bash
   git fetch origin
   git checkout prod
   git pull --ff-only origin prod
   git tag -a v1.0.2 -m "Release v1.0.2"
   git push origin v1.0.2
   ```

7. Tag push edilince `.github/workflows/macos-release.yml` çalışır ve şunları
   yapar:
   - macOS arm64 runner'da testleri çalıştırır.
   - PyInstaller ile `.app` üretir.
   - `SST-Composite-Optimizer-v1.0.2-macOS-arm64.zip` oluşturur.
   - SHA-256 hesaplar.
   - Public `CompositeOptimizer-downloads` reposunda GitHub Release asset'i
     yayınlar.
   - `gh-pages` branch'inde `index.html`, `versions.json` ve
     `updates/macos-arm64.json` dosyalarını günceller.

## Yayın Sonrası Kontroller

Release tamamlandıktan sonra şunları kontrol et:

1. Public release sayfası açılıyor mu?
   `https://github.com/yavuzyigitmuhammetali/CompositeOptimizer-downloads/releases`
2. Public indirme sayfasında yeni sürüm tabloda görünüyor mu?
   `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
3. Manifest yeni sürümü gösteriyor mu?
   `updates/macos-arm64.json`
4. ZIP indiriliyor mu?
5. SHA-256 manifestteki değerle eşleşiyor mu?
6. ZIP içindeki `.app` macOS arm64 cihazda açılıyor mu?

Yerel hızlı doğrulama örneği:

```bash
shasum -a 256 SST-Composite-Optimizer-v1.0.2-macOS-arm64.zip
unzip SST-Composite-Optimizer-v1.0.2-macOS-arm64.zip
file "SST Composite Optimizer.app/Contents/MacOS/SST Composite Optimizer"
codesign --verify --deep --strict --verbose=1 "SST Composite Optimizer.app"
```

## Kullanıcıya Ne Gönderilir?

Kullanıcıya private repo erişimi verilmez. Kullanıcıya public indirme sayfası
veya doğrudan public release linki gönderilir:

- Tüm sürümler:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
- Belirli release:
  `https://github.com/yavuzyigitmuhammetali/CompositeOptimizer-downloads/releases/tag/v1.0.1`

Eski release'ler silinmediği sürece tabloda kalır. Kullanıcı gerekirse eski
sürümü manuel indirip geri dönebilir.

## Uygulama İçi Güncelleme Kontrolü

Uygulama açıldıktan kısa süre sonra public manifesti kontrol eder:

```text
https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/macos-arm64.json
```

Kullanıcı manuel olarak `Help > Check for Updates...` menüsünden de kontrol
başlatabilir. Yeni sürüm varsa dialog şunları gösterir:

- Mevcut sürüm
- Yeni sürüm
- Release notu
- `Download Latest`
- `All Versions`
- `Later`

`Download Latest` public macOS arm64 ZIP linkini, `All Versions` ise public
indirme tablosunu açar.

## macOS İlk Açılış Notu

Uygulama şimdilik Apple Developer ID ile notarize edilmedi. Bu yüzden macOS ilk
açılışta şu uyarıyı gösterebilir:

```text
Apple, "SST Composite Optimizer" öğesinin Mac'inize zarar verebilecek veya
gizliliğinizi ihlal edebilecek bir kötü amaçlı yazılım içermediğini doğrulayamadı.
```

Sadece sağ tık `Open/Aç` her zaman yeterli olmayabilir. Çalıştırmak için:

1. Uygulamayı `Applications` klasörüne taşı.
2. Uygulamayı açmayı dene.
3. Uyarı gelirse `Bitti` seç.
4. `System Settings > Privacy & Security` ekranına git.
5. Alt kısımdaki `SST Composite Optimizer engellendi` benzeri mesajda
   `Open Anyway / Yine de Aç` butonuna bas.
6. Uygulamayı tekrar aç ve çıkan son uyarıda `Open/Aç` seç.

Geliştirici/test ortamında quarantine attribute'u terminalden de kaldırılabilir:

```bash
xattr -dr com.apple.quarantine "/Applications/SST Composite Optimizer.app"
```

Profesyonel dağıtımda bu uyarıyı kaldırmanın kalıcı yolu Apple Developer ID ile
imzalama ve notarization sürecini eklemektir.

## Public Sayfa Nasıl Güncelleniyor?

Public HTML, `tools/render_downloads_site.py` tarafından üretilir. Bu nedenle
indirme sayfasındaki kalıcı metin değişiklikleri doğrudan public repo'da elle
yapılmamalı; önce bu script güncellenmelidir. Aksi halde bir sonraki release
HTML'i yeniden üretirken elle yapılan değişiklikleri ezebilir.

Gerektiğinde mevcut public `versions.json` kullanılarak sayfa tekrar üretilebilir.

## Sorun Giderme

- Public release oluşmadıysa tag'in `prod` commit'ine basıldığını kontrol et.
- Workflow `DOWNLOADS_REPO_TOKEN` hatası verirse private repo Actions secret'ını
  kontrol et.
- Pages tablosu güncellenmiyorsa public repo `gh-pages` branch'inin güncellendiğini
  ve Pages'in `gh-pages / root` ayarında olduğunu kontrol et.
- Kullanıcı macOS'ta uygulamayı açamıyorsa `Privacy & Security > Open Anyway /
  Yine de Aç` adımını özellikle söyle.
