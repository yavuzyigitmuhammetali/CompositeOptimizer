# Public Desktop Release ve Güncelleme Süreci

Bu proje kaynak kodu private `CompositeOptimizer` reposunda tutar ve yalnızca
oluşturulmuş uygulama paketlerini public `CompositeOptimizer-downloads` reposuna
yayınlar.

## Mevcut Yapı

- Private kaynak repo: `yavuzyigitmuhammetali/CompositeOptimizer`
- Public dağıtım repo: `yavuzyigitmuhammetali/CompositeOptimizer-downloads`
- Public indirme sayfası:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
- Public update manifestleri:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/macos-arm64.json`
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/windows-x64.json`
- Aktif platformlar: `macos-arm64`, `windows-x64`
- Hazır fakat şimdilik yayınlanmayan platform sütunu: `linux-x64`
- İlk updater destekli sürüm: `v1.0.1`
- İlk Windows destekli sürüm hedefi: `v1.0.4`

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

Örnek sürüm: `1.0.4`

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
5. PR `prod` hedefliyorsa `desktop release` workflow'u macOS arm64 ve Windows
   x64 için build/test/artifact doğrulaması yapar.
6. `prod` güncel ve doğrulanmışsa tag oluştur:

   ```bash
   git fetch origin
   git checkout prod
   git pull --ff-only origin prod
   git tag -a v1.0.4 -m "Release v1.0.4"
   git push origin v1.0.4
   ```

7. Tag push edilince `.github/workflows/macos-release.yml` çalışır ve şunları
   yapar:
   - macOS arm64 runner'da testleri çalıştırır.
   - PyInstaller ile `.app` üretir.
   - `SST-Composite-Optimizer-v1.0.4-macOS-arm64.zip` oluşturur.
   - Windows x64 runner'da testleri çalıştırır.
   - PyInstaller ile `SST Composite Optimizer.exe` içeren klasörü üretir.
   - `SST-Composite-Optimizer-v1.0.4-Windows-x64.zip` oluşturur.
   - Her iki ZIP için SHA-256 hesaplar.
   - Public `CompositeOptimizer-downloads` reposunda iki GitHub Release asset'i
     yayınlar.
   - `gh-pages` branch'inde `index.html`, `versions.json` ve
     `updates/macos-arm64.json`, `updates/windows-x64.json` dosyalarını günceller.

## Yayın Sonrası Kontroller

Release tamamlandıktan sonra şunları kontrol et:

1. Public release sayfası açılıyor mu?
   `https://github.com/yavuzyigitmuhammetali/CompositeOptimizer-downloads/releases`
2. Public indirme sayfasında yeni sürüm tabloda görünüyor mu?
   `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
3. Manifest yeni sürümü gösteriyor mu?
   `updates/macos-arm64.json` ve `updates/windows-x64.json`
4. ZIP indiriliyor mu?
5. SHA-256 manifestteki değerle eşleşiyor mu?
6. ZIP içindeki `.app` macOS arm64 cihazda açılıyor mu?
7. ZIP içindeki `SST Composite Optimizer.exe` Windows x64 cihazda açılıyor mu?

Yerel hızlı doğrulama örneği:

```bash
shasum -a 256 SST-Composite-Optimizer-v1.0.4-macOS-arm64.zip
unzip SST-Composite-Optimizer-v1.0.4-macOS-arm64.zip
file "SST Composite Optimizer.app/Contents/MacOS/SST Composite Optimizer"
codesign --verify --deep --strict --verbose=1 "SST Composite Optimizer.app"
```

Windows hızlı doğrulama örneği:

```powershell
Get-FileHash .\SST-Composite-Optimizer-v1.0.4-Windows-x64.zip -Algorithm SHA256
Expand-Archive .\SST-Composite-Optimizer-v1.0.4-Windows-x64.zip -DestinationPath .\sst-windows-test -Force
& ".\sst-windows-test\SST Composite Optimizer\SST Composite Optimizer.exe"
```

## Kullanıcıya Ne Gönderilir?

Kullanıcıya private repo erişimi verilmez. Kullanıcıya public indirme sayfası
veya doğrudan public release linki gönderilir:

- Tüm sürümler:
  `https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/`
- Belirli release:
  `https://github.com/yavuzyigitmuhammetali/CompositeOptimizer-downloads/releases/tag/v1.0.4`

Eski release'ler silinmediği sürece tabloda kalır. Kullanıcı gerekirse eski
sürümü manuel indirip geri dönebilir.

## Uygulama İçi Güncelleme Kontrolü

Uygulama açıldıktan kısa süre sonra çalıştığı platformun public manifestini
kontrol eder:

```text
https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/macos-arm64.json
https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/updates/windows-x64.json
```

Kullanıcı manuel olarak `Help > Check for Updates...` menüsünden de kontrol
başlatabilir. Yeni sürüm varsa dialog şunları gösterir:

- Mevcut sürüm
- Yeni sürüm
- Release notu
- `Download Latest`
- `All Versions`
- `Later`

`Download Latest` aktif platformun ZIP linkini, `All Versions` ise public indirme
tablosunu açar.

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
Renderer aynı sürüm altında birden fazla platform download kaydını korur; örneğin
önce `macos-arm64`, sonra `windows-x64` çağrılırsa `versions.json` içindeki iki
download linki de aynı sürüm satırında kalır.

## Sorun Giderme

- Public release oluşmadıysa tag'in `prod` commit'ine basıldığını kontrol et.
- Workflow `DOWNLOADS_REPO_TOKEN` hatası verirse private repo Actions secret'ını
  kontrol et.
- Pages tablosu güncellenmiyorsa public repo `gh-pages` branch'inin güncellendiğini
  ve Pages'in `gh-pages / root` ayarında olduğunu kontrol et.
- Kullanıcı macOS'ta uygulamayı açamıyorsa `Privacy & Security > Open Anyway /
  Yine de Aç` adımını özellikle söyle.
- Kullanıcı Windows'ta SmartScreen uyarısı görürse `More info > Run anyway`
  seçmesi gerekebilir. Bu uyarının kalıcı çözümü Windows code signing eklemektir.
