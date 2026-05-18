# CompositeOptimizer

## Kullanım Kılavuzu ve Devir Teslim (Handover) Dokümanı

**Belge sürümü:** 1.0  
**Son güncelleme:** 2026-03-29  
**Proje kökü:** `CompositeOptimizer`  

---

## Yönetici Özeti

Bu proje, kompozit laminat istif sıralarını otomatik üretmek için geliştirilmiş bir masaüstü optimizasyon uygulamasıdır. Kullanıcı; panel kalınlıklarını, ply açı adetlerini, zorunlu kuralları ve tercih edilen kalite hedeflerini girer. Sistem de bu taleplere uyan, üretilebilirliği ve mühendislik kurallarını mümkün olduğunca koruyan istif çözümleri üretir.

İş açısından bakıldığında uygulama şunu yapar:

- Farklı kalınlıktaki paneller için tek tek elle dizilim yazma işini azaltır.
- İnsan hatasını düşürür.
- Kural ihlallerini görünür hale getirir.
- Birden fazla çözümü hızlı karşılaştırmayı sağlar.
- Sonuçları JSON, PNG ve detaylı PDF olarak dışarı aktarır.

Teknik açıdan bakıldığında uygulama şunu yapar:

- Python ile yazılmıştır.
- Arka planda Google OR-Tools CP-SAT solver kullanır.
- Kural motoru modülerdir; yeni kurallar ayrı sınıflar olarak eklenebilir.
- UI ile solver birbirinden ayrılmıştır; aralarında JSON-lines tabanlı worker protokolü vardır.
- Projede `ortools==9.15.6755`, `PySide6==6.10.2` ve `Python 3.14.3` hedeflenmiştir.

Bu belgenin ana iddiası şudur: Ekip değişse bile yeni gelen kişi bu dokümandan başlayarak sistemi kullanabilir, anlayabilir, debug edebilir ve geliştirmeyi sürdürebilir.

---

## İçindekiler

1. [Proje Kavramları ve Sözlük](#proje-kavramları-ve-sözlük)
2. [Bölüm 1: Projeye Genel Bakış ve Kullanıcı Kılavuzu](#bölüm-1-projeye-genel-bakış-ve-kullanıcı-kılavuzu-yöneticiler-ve-teknisyenler-için)
3. [Bölüm 2: Teknik Mimari ve Geliştirme Süreci](#bölüm-2-teknik-mimari-ve-geliştirme-süreci-gelecekteki-geliştiriciler-için)
4. [Bölüm 3: Google OR-Tools Derinlemesine İnceleme](#bölüm-3-google-or-tools-derinlemesine-inceleme)
5. [Operasyonel Riskler ve Bilinen Kritik Notlar](#operasyonel-riskler-ve-bilinen-kritik-notlar)
6. [Kaynakça](#kaynakça)

---

## Proje Kavramları ve Sözlük

Bu bölüm, hem teknik olmayan hem teknik kullanıcıların aynı dili konuşabilmesi için hazırlanmıştır.

| Terim | Basit Anlamı | Teknik Karşılığı |
|---|---|---|
| Panel | Üretilecek parçaların her biri | `panels[]` girdisi |
| Ply | Bir katman | Grid içindeki aktif hücre |
| Açı | Katmanın yönü | `0`, `90`, `+45`, `-45` |
| DROP | O panelde o satırda katman yok | `active[r][p] == 0` |
| Lock | “Bu hücre böyle olmak zorunda” işareti | `locks` |
| Hard kural | İhlali kabul edilmeyen kural | `apply_hard()` |
| Soft kural | İhlal edilebilir ama ceza yazılır | `add_soft()` |
| Penalty | İhlal puanı | Objective içindeki ceza terimi |
| Solver | En iyi çözümü arayan motor | OR-Tools CP-SAT |
| Deterministic mod | Tekrarlanabilir koşu | Genelde `workers=1`, sabit seed |
| LIVE modu | Çözümü akış halinde iyileştiren mod | Worker callback + leaderboard |
| TEST modu | Amaç fonksiyonu kapalı, uygun çözümleri akıtan mod | Feasible streaming |

Bir analoji ile düşünürsek:

- Bir lojistik planlama yazılımı nasıl “A fabrikasından B deposuna hangi araç hangi sırayla gidecek?” sorusunu kurallara göre çözüyorsa,
- Bu proje de “Hangi panelde hangi satırda hangi ply açısı kullanılacak?” sorusunu kurallara göre çözer.

Fark şu: burada araç yerine ply, rota yerine istif düzeni, trafik kuralı yerine kompozit tasarım/üretim kuralı vardır.

---

# Bölüm 1: Projeye Genel Bakış ve Kullanıcı Kılavuzu (Yöneticiler ve Teknisyenler İçin)

## 1.1 Projenin amacı nedir, hangi problemi çözer?

Kompozit üretimde en zor işlerden biri, farklı kalınlığa sahip paneller için uygun istif sırasını elle kurmaktır. Bu iş sadece “kaç tane 0°, kaç tane 90° kullanacağım?” sorusundan ibaret değildir. Aynı zamanda:

- yüzeyde hangi açıların olacağı,
- drop bölgelerinin nasıl dağıtılacağı,
- simetri istenip istenmediği,
- art arda gelen açı değişimlerinin ne kadar sert olacağı,
- aynı açının aşırı kümelenip kümelenmediği,
- +45 ve -45 dengesinin korunup korunmadığı

gibi çok sayıda kural birlikte düşünülmelidir.

Elle çalışıldığında tipik sorunlar şunlardır:

- Bir kuralı düzeltirken başka bir kuralı bozmak,
- Paneller arası kalınlık düşüşünü tutarlı yönetememek,
- Aynı problemi her mühendis veya teknisyenin farklı çözmesi,
- Kalite kontrol sırasında fark edilen hatalar nedeniyle iterasyon sayısının artması.

Bu yazılımın temel amacı, bu karmaşık karar alanını bilgisayarın sistematik şekilde taramasını sağlamaktır.

### Gerçek hayattan basit örnek

Sekiz paneliniz olduğunu düşünün:

- `P1` en kalın panel,
- `P8` en ince panel.

Her panel için kaç adet `0`, `90`, `+45`, `-45` kullanılacağını biliyorsunuz. Ama tam sıralamayı yazmanız gerekiyor.

Elle çözüm üretmek, yüzlerce kartı masaya dizip:

1. “Bunlar simetrik olsun.”
2. “Yüzeyde drop olmasın.”
3. “+45 ile -45 dengesini çok bozmayayım.”
4. “Aynı açılar uzun bloklar halinde toplanmasın.”
5. “Komşu paneller arasında ani kopmalar olmasın.”

demeye benzer.

Program, tam olarak bu kart dizme işini otomatik yapar.

## 1.2 Programın temel özellikleri

Uygulamanın günlük kullanımda öne çıkan özellikleri:

### 1.2.1 Panel bazlı giriş

Kullanıcı her panel için şu adetleri girer:

- `count0`
- `count90`
- `count45`
- `countm45`

Toplamları panel kalınlığını oluşturur.

### 1.2.2 Kural seti tanımlama

Kullanıcı çeşitli kuralları açıp kapatabilir:

- `Symmetry`
- `Balance`
- `GeneralDisorientation`
- `ExternalPlies`
- `NoSurfaceDrop`
- `MaxGrouping`
- `RegularDistribution`
- `DropOff*` ailesi
- `SameAngleAdjacency`
- `InterlaminarShear`
- `OrientationPercentage`
- `Coupling`, `LateralBending`, `BucklingPlacement`

Her kural için:

- aktif/pasif,
- `HARD` veya `SOFT`,
- ağırlık (`weight`),
- parametreler (`params`)

ayarlanabilir.

### 1.2.3 Paint Grid / kilitleme

Belirli hücrelere önceden zorunlu değer atanabilir.

Örneğin:

- “3. satır, 4. panel mutlaka `90` olacak.”
- “Aynı satırın daha ince panel tarafı `DROP` olacak.”

Bu özellik, saha tecrübesi veya önceden kabul edilmiş tasarım kararlarını modele sabitlemek için kullanılır.

### 1.2.4 LIVE ve TEST solve modları

UI tarafında önerilen iki ana çalışma modu vardır:

- `LIVE`: Amaç fonksiyonu açık çalışır, daha iyi çözümler geldikçe akar, `Next` ile yeni arama başlatılabilir.
- `TEST`: Amaç fonksiyonu kapalıdır, uygun olan çözümler akıtılır; kuralların feasibility davranışını görmek için yararlıdır.

Eski motor modları (`single_best`, `timed`, `n_best`) hâlâ engine/API tarafında desteklenir ama günlük etkileşimli kullanım için UI `LIVE` / `TEST` yaklaşımını öne çıkarır.

### 1.2.5 Görselleştirme ve raporlama

Sistem sonuçları:

- ekranda büyük önizleme,
- küçük resimler,
- çözüm listesi,
- metrik/uyum özeti,
- JSON,
- PNG,
- detaylı PDF rapor,
- malzeme girilmişse ABD raporu

olarak sunar.

## 1.3 Programın genel işleyiş mantığı

Bu uygulamanın işleyişini en basit haliyle şu akış özetler:

1. Kullanıcı panel adetlerini girer.
2. Kullanıcı kuralları seçer.
3. Gerekirse bazı hücreleri kilitler.
4. Solver, önce “geçerli bir çözüm var mı?” sorusunu cevaplar.
5. Sonra soft kurallara göre daha iyi çözümler arar.
6. Bulunan çözümler ekranda ve artifakt klasöründe saklanır.
7. Kullanıcı en uygun çözümü seçip dışarı aktarır.

### Pratik yorum

Bu yazılım “tek bir doğru cevap” üretmekten çok, “kurallara uyan iyi cevaplar havuzu” üretir.

Bu nedenle:

- iki farklı koşuda iki farklı ama yine de geçerli çözüm görülebilir,
- çok iş parçacıklı koşularda çözüm sırası değişebilir,
- deterministic mod açıldığında tekrar üretilebilirlik artar.

## 1.4 Günlük kullanım adımları

### 1.4.1 Uygulamayı başlatma

Geliştirme ortamında uygulama şu komutla açılır:

```bash
./.venv/bin/python -m sst.ui_main
```

### 1.4.2 Panel girişlerini hazırlama

Sol taraftaki Basic Mode panelinde:

1. Panel sayısını belirleyin.
2. Her panel için `0`, `90`, `+45`, `-45` adetlerini girin.
3. Panelleri mutlaka kalından inceye sıralayın.

Bu çok önemlidir. Sistem panel sırasını sessizce düzeltmez; yanlış sırayı hata olarak kabul eder.

### 1.4.3 Gerekirse malzeme tanımlayın

ABD hesabı istenecekse:

- material kartları,
- global kart,
- panel bazlı override,
- ply bazlı override

tanımlanabilir.

Not: malzeme bilgisi çözümün optimizasyonunu etkilemez; çözüm sonrası ABD hesabı için kullanılır.

### 1.4.4 Kural setini seçin

Kural seti paneli üzerinden:

- kuralları açın/kapatın,
- `HARD` / `SOFT` seçin,
- ağırlıkları ayarlayın.

Genel kural:

- Üretim açısından pazarlık kabul etmeyen kurallar `HARD`,
- kaliteyi iyileştiren ama bazen ödün verilebilen kurallar `SOFT`

olarak tanımlanmalıdır.

### 1.4.5 Çözüm modunu seçin

Öneri:

- Gündelik keşif için `LIVE`
- Sadece feasibility ve çeşit görmek için `TEST`
- API/otomasyon için `single_best`, `timed`, `n_best`

### 1.4.6 Sonuçları değerlendirin

Sağ panelde şunlara bakın:

- en iyi penalty değeri,
- çözüm görseli,
- kural raporu,
- metrikler,
- alternatif çözümler,
- export seçenekleri.

### 1.4.7 Dışa aktarma

Tipik çıktılar:

- JSON: başka sistemlere aktarmak için
- PNG: görsel paylaşım için
- PDF: toplantı veya teknik rapor için

UI koşularında artifaktlar varsayılan olarak:

```text
artifacts/ui_runs/<timestamp>_<job_id>/
```

altına yazılır.

## 1.5 Günlük kullanımda dikkat edilmesi gereken noktalar

### 1.5.1 Panel sırası yanlışsa solver değil veri hatalıdır

Kalın panel solda, ince panel sağda olmalıdır. Bu kural bozulursa drop mantığı ve monotonluk bozulur.

### 1.5.2 `DROP` kullanıcı hedefi değildir

Basic Mode’da kullanıcı hedef olarak `DROP` yazmaz. `DROP`, paneller arası kalınlık farkından doğal olarak oluşur.

### 1.5.3 Çok fazla lock vermek modeli gereksiz daraltabilir

Lock özelliği faydalıdır ama aşırı kullanılırsa:

- çözüm uzayını küçültür,
- infeasible olasılığını artırır,
- solver’ı “yaratıcı” çözümlerden mahrum bırakır.

### 1.5.4 `HARD` kural sayısı arttıkça infeasible riski artar

Özellikle birlikte kullanıldığında şu kombinasyonlar dikkat ister:

- `Symmetry` + tek/çift katman uyumsuzluğu,
- `Balance` + hedef adet dengesizliği,
- `ExternalPlies` + yüzey açı kısıtları,
- `NoSurfaceDrop` + çok agresif drop beklentisi.

### 1.5.5 Çok iş parçacıklı solve daha hızlı olabilir ama bire bir aynı sonucu vermeyebilir

Deterministik kalite kontrol koşuları için:

- `deterministic = true`
- `num_search_workers = 1`
- sabit `random_seed`

tercih edilmelidir.

### 1.5.6 Malzeme ayarı optimizasyonu değil raporlamayı etkiler

Malzeme girişi hatalıysa solve yine çalışabilir; ancak ABD raporu gibi çözüm sonrası hesaplar devre dışı kalabilir.

## 1.6 Sık görülen kullanıcı hataları ve anlamları

| Durum | Muhtemel neden | Yapılması gereken |
|---|---|---|
| `INVALID_INPUT` | Panel sırası, lock çakışması veya bozuk rule parametresi | Girdiyi düzeltin |
| `INFEASIBLE` | Hard kurallar bir arada çözümsüz | Hard/soft dengesini ve hedef adetleri kontrol edin |
| Her koşuda farklı çözüm | Çok worker ve nondeterministik arama | Deterministic mod kullanın |
| ABD raporu butonu pasif | Malzeme kartı doğrulama hatası | Materials yapılandırmasını düzeltin |
| Çözüm geliyor ama “istenen kalite değil” | Soft kural ağırlıkları dengesiz | Rule weight tuning yapın |

## 1.7 Kullanıcı için önerilen operasyon prosedürü

Kurumsal kullanımda önerilen kısa prosedür:

1. Panel girişlerini ikinci bir kişiyle teyit edin.
2. Önce `TEST` modunda feasibility kontrolü yapın.
3. Sonra `LIVE` veya `timed` modda kalite optimizasyonuna geçin.
4. Aynı işi iki kez kıyaslayacaksanız deterministic koşu alın.
5. Seçilen çözümü JSON + PNG + PDF olarak arşivleyin.
6. Üretim öncesi lock kullanılan çözümlerde lock listesini ayrıca kayıt altında tutun.

---

# Bölüm 2: Teknik Mimari ve Geliştirme Süreci (Gelecekteki Geliştiriciler İçin)

## 2.1 Mimari genel görünüm

```mermaid
flowchart LR
    UI["PySide6 Desktop UI"] --> RC["RunController"]
    RC --> WP["Worker Process"]
    UI --> API["Basic Mode API"]
    WP --> API
    API --> VAL["InputValidator"]
    API --> PROB["SSTProblem"]
    PROB --> VARS["Model Variables"]
    PROB --> CORE["Core Constraints"]
    PROB --> RULES["Rule Classes"]
    PROB --> ENG["Solve Engine / Staged Solve"]
    ENG --> OR["Google OR-Tools CP-SAT"]
    OR --> OUT["Solutions / Metrics / Artifacts"]
    OUT --> UI
    OUT --> REP["PNG / PDF / ABD Reports"]
```

Bu mimarinin ana amacı, kullanıcı arayüzü ile optimizasyon çekirdeğini gevşek bağlı tutmaktır.

Avantajları:

- UI değişse bile solver çekirdeği korunur.
- API ve worker aynı solve mantığını kullanır.
- Testler doğrudan solver katmanına yazılabilir.
- İleride CLI, servis veya batch entegrasyonu eklemek daha kolay olur.

## 2.2 Klasör yapısı ve sorumluluklar

| Yol | Sorumluluk |
|---|---|
| `sst/ui_*`, `sst/ui/` | PySide6 masaüstü arayüzü |
| `sst/run_controller.py` | LIVE/TEST yaşam döngüsü ve leaderboard akışı |
| `sst/worker_main.py` | UI ile solver arasındaki subprocess köprüsü |
| `sst/api/basic_mode_service.py` | Stabil Basic Mode API giriş noktası |
| `sst/solve/` | Solve modları, engine ve staged pipeline |
| `sst/model/` | Decision variable, core constraint ve yardımcı model yapıları |
| `sst/rules/` | Modüler kural sınıfları |
| `sst/scoring/` | Çözüm kalite metrikleri |
| `sst/reporting/` | Detaylı değerlendirme ve PDF üretimi |
| `sst/abd/` | Malzeme/ABD hesabı |
| `sst/visualization/` | PNG görselleştirme |
| `tests/` | Birim, entegrasyon, smoke ve robustness testleri |
| `tools/` | Benchmark, quality gate ve yardımcı scriptler |
| `docs/` | Teknik referans dokümanları |

## 2.3 Ana veri akışı

### 2.3.1 UI tarafı

`sst.ui_main` uygulamayı başlatır. Eğer worker argümanı verilmemişse UI açılır, verilmişse worker süreci başlar.

UI içinde:

- `MainWindow` temel orkestratördür.
- `BasicModePanel` girişleri toplar.
- `RuleSetPanel` kural konfigürasyonu taşır.
- `SolveModePanel` solve modunu ve parametreleri taşır.
- `ResultsPanel` sonuç, leaderboard, export ve ABD işlemlerini gösterir.

### 2.3.2 Controller / Worker tarafı

`RunController` özellikle `LIVE`, `LIVE_DIVERSIFIED`, `LIVE_SMART` ve `TEST` modlarının yaşam döngüsünü yönetir.

Görevleri:

- run başlatmak,
- stop etmek,
- `Next` mantığını yürütmek,
- tekrarları engellemek için ban/no-good listesi taşımak,
- Top-N leaderboard üretmek.

`worker_main.py` ise JSON-lines üzerinden mesaj okuyup solver çağırır ve tekrar JSON-lines ile cevap döndürür.

### 2.3.3 API / Solver tarafı

`solve_basic_mode()` çağrısı şu işleri yapar:

1. Girdiyi parse eder.
2. Validation üretir.
3. Rule objelerini yaratır.
4. `SSTProblem` nesnesini oluşturur.
5. İlgili solve modunu (`single_best`, `timed`, `n_best`) çağırır.
6. Sonuçları UI dostu sözlük yapısına çevirir.

## 2.4 Modelleme mantığı

Projenin kalbi `SSTProblem` sınıfıdır.

### 2.4.1 Karar değişkenleri

Model özünde şu kararlara bakar:

- Her model satırının açısı nedir?
- Her panelde ilgili satır aktif mi, yoksa `DROP` mu?
- Her panelde her açıdan kaç adet vardır?

Basitleştirilmiş matematiksel ifade:

```text
angle[r] ∈ {0, 90, +45, -45}
active[r,p] ∈ {0,1}
drop[r,p] = 1 - active[r,p]
```

Ve panel bazlı adet eşitliği:

```text
count_theta[p,a] = Σ row_weight[r] * cell_is[r,p,a]
```

### 2.4.2 Core constraints

İşin omurgasını oluşturan temel kısıtlar:

```text
Σ row_weight[r] * active[r,p] = T[p]
active[r,p] >= active[r,p+1]
count_theta[p,a] = target[p,a]
```

Bunların anlamı:

- Her panelin tam kalınlığı tutacak.
- Kalın panelde düşen katman, daha ince panele doğru geri gelmeyecek.
- İstenen açı adetleri tam karşılanacak.

### 2.4.3 Symmetry varsa yarım laminat modeli

Önemli performans kararı:

Eğer `Symmetry` kuralı `HARD` ise, solver tüm laminatı modellemek yerine yarım laminatı modelleyebilir. Satır ağırlıkları (`row_weights`) ile simetrik karşılıklar iki kat sayılır.

Bu yaklaşım:

- değişken sayısını azaltır,
- aramayı hızlandırır,
- simetrik çözümleri daha doğal üretir.

## 2.5 Staged solve yaklaşımı

Proje, solve işini tek hamlede değil aşamalı düşünür.

Varsayılan aşamalar:

1. `feasible`
2. `optimize_core`
3. `polish`

### 2.5.1 Feasible aşaması

Amaç:

- sadece çözülebilir bir çözüm bulmak.

Bu aşamada tipik olarak hard kurallar ön plandadır.

### 2.5.2 Optimize core aşaması

Amaç:

- ucuz ve etkili soft kuralları devreye alıp çözümü temel kalite seviyesine taşımak.

### 2.5.3 Polish aşaması

Amaç:

- daha ağır veya daha ince kalite kurallarını devreye almak,
- lexicographic veya epsilon-delta benzeri rafine iyileştirmeler yapmak.

Özellikle `InterlaminarShear`, `SameAngleAdjacency`, `RegularDistribution` gibi kalite odaklı kurallar bu aşamada önem kazanır.

## 2.6 Rule mimarisi

Projede kural sistemi bilinçli olarak modüler tasarlanmıştır.

Temel arayüz:

```python
class Rule:
    name = "Rule"
    supports_soft = True
    supports_hard = True

    def apply_hard(self, model, vars, data, assumption=None):
        ...

    def add_soft(self, model, vars, data):
        ...
```

Bu tasarımın avantajı:

- yeni kural eklemek kolaydır,
- aynı kural hem hard hem soft davranış verebilir,
- UI/API tarafında kural listesi veri odaklı yönetilir.

### 2.6.1 Hard kural yazma mantığı

Hard kural, modelin çözüm uzayını keser.

Örnek:

```python
class NoSurfaceDropRule(Rule):
    name = "NoSurfaceDrop"

    def apply_hard(self, model, vars, data, assumption=None):
        active = vars["active"]
        for r_full in range(min(n_surface, R_full)):
            for p in range(P):
                model.Add(active[row_map[r_full]][p] == 1)
```

Bu, “yüzeyde drop yasak” demektir.

### 2.6.2 Soft kural yazma mantığı

Soft kural, ihlali yasaklamaz; ceza değişkeni üretir.

Örnek genel şablon:

```python
def add_soft(self, model, vars, data):
    violation = model.NewBoolVar("my_violation")
    ...
    return [(violation, self.config.weight)]
```

Sonra objective şu genel mantıkla oluşur:

```text
Minimize Σ(weight_i * violation_i)
```

## 2.7 Devralacak geliştirici nereden başlamalı?

Önerilen okuma sırası:

1. `README.md`
2. `docs/basic_mode_api.md`
3. `sst/api/basic_mode_service.py`
4. `sst/solve/problem.py`
5. `sst/solve/staged.py`
6. `sst/model/variables.py` ve `sst/model/constraints.py`
7. `sst/rules/base.py` ve örnek birkaç rule dosyası
8. `sst/worker_main.py`
9. `sst/run_controller.py`
10. `sst/ui/main_window.py`
11. ilgili test dosyaları

### Neden bu sıra?

- Önce dış davranışı anlarsınız.
- Sonra request/response şekli netleşir.
- Sonra solver modelinin iskeleti görülür.
- En son UI akışına girerek bütün resmi tamamlamış olursunuz.

## 2.8 Koddaki kaybolmayı önlemek için zihinsel harita

Yeni geliştirici için en kritik ayrım:

### 2.8.1 “Girdi doğrulama” ile “solver infeasibility” aynı şey değildir

- Validation: daha solve başlamadan bulunan veri/konfigürasyon hatası.
- Infeasibility: veri geçerli olsa da seçilen hard kuralların birlikte çözümsüz olması.

### 2.8.2 “Business rule” ile “solver heuristic” aynı şey değildir

Örnek:

- `Symmetry`, `Balance`, `NoSurfaceDrop`: iş/mühendislik kuralı.
- `SameAngleAdjacency`, `RegularDistribution`: çoğu durumda kalite heuristiği.

Bu ayrım dokümantasyonda ve UI dilinde korunmalıdır.

### 2.8.3 “Optimize etmek” ile “raporlamak” ayrı katmanlardır

- Solver çözümü üretir.
- Scoring ve reporting çözümü değerlendirir.
- ABD modülü çözümü fiziksel malzeme kartlarıyla yorumlar.

## 2.9 Çalıştırma, test ve kalite kontrol

### 2.9.1 Önerilen Python ortamı

Projede önerilen interpreter:

```bash
./.venv/bin/python
```

Doğrulanmış sürümler:

- Python `3.14.3`
- OR-Tools `9.15.6755`

### 2.9.2 Bağımlılık kurulumu

```bash
./.venv/bin/python -m pip install -r requirements.txt
```

### 2.9.3 UI çalıştırma

```bash
./.venv/bin/python -m sst.ui_main
```

### 2.9.4 Testler

Projede mevcut çalışma anında `371 tests collected` görülmüştür.

Önerilen test komutları:

```bash
./.venv/bin/python -m pytest -q -m "not gap and not slow"
./.venv/bin/python -m pytest -q
```

### 2.9.5 Quality gate

```bash
./.venv/bin/python -m tools.quality_gate --skip-gap --profile baseline
./.venv/bin/python -m tools.quality_gate --include-slow --skip-gap --profile full
./.venv/bin/python -m tools.quality_gate --include-slow --skip-gap --profile extreme
```

### 2.9.6 Benchmark ve tuning

Tuning kararı verirken doğrudan üretim kodunu değiştirmek yerine önce:

- `docs/cp_sat_solver_tuning_reference.md`
- `tools/bench_regular_distribution.py`
- `tools/bench_same_angle_adjacency.py`

üzerinden veri toplanmalıdır.

## 2.10 Yeni kural ekleme prosedürü

Yeni rule geliştirirken önerilen yol:

1. İş kuralını doğal dilden teknik dile çevirin.
2. Kuralın `HARD` mı `SOFT` mu olduğuna karar verin.
3. `sst/rules/` altında ayrı dosya açın.
4. `Rule` sınıfından türetin.
5. Gerekirse `apply_hard()` ve `add_soft()` ikisini de yazın.
6. `_RULES_REGISTRY` içine ekleyin.
7. API şema dokümantasyonunu güncelleyin.
8. UI parametre paneline gerekiyorsa kontrol ekleyin.
9. En az şu testleri yazın:
   - normal durum,
   - sınır durum,
   - infeasible durum,
   - performans/regresyon durumu.

### Rule yazarken dikkat edilmesi gerekenler

- Objective coefficient taşmasını düşünün.
- `int64` sınırlarını unutmayın.
- Drop ve aktif hücre mantığını karıştırmayın.
- Half-laminate senaryosunda `row_map_full_to_model` kullanımını doğru yapın.
- Gerekmedikçe tam-grid state kurmayın; strided/banded yaklaşım düşünün.

## 2.11 Live diversified ve no-good ban mantığı

Sistem yalnızca “yeni çözüm bul” demez; gerekirse “eskisinin aynısını tekrar bulma” da der.

Bu amaçla:

- worker çözümden bir `no_good` özeti çıkarır,
- `RunController` bunu session bazlı ban listesinde tutar,
- sonraki solve çağrısında aynı çözümün tam tekrarını yasaklayan no-good constraint eklenir.

Bu, özellikle `LIVE_DIVERSIFIED` ve `LIVE_SMART` modlarında çözüm çeşitliliğini artırır.

## 2.12 Artifact, log ve çıktı yönetimi

Başlıca çıktı tipleri:

- solve request JSON
- solution JSON
- solution PNG
- detailed PDF
- ABD report

Üretim disiplininde öneri:

- her kritik koşu için seed, worker sayısı ve rule set snapshot’ı saklanmalı,
- export edilen dosyalar çözüm imzası veya job id ile izlenebilir olmalı,
- kalite karşılaştırmaları deterministic koşu üzerinden yapılmalı.

---

# Bölüm 3: Google OR-Tools Derinlemesine İnceleme

## 3.1 OR-Tools tam olarak nedir?

### 3.1.1 Kodlama bilmeyen birine anlatır gibi

OR-Tools, çok zor planlama ve optimizasyon problemlerini çözmek için geliştirilmiş bir “karar motorları kutusu”dur.

Bir insan uzman saatlerce düşünüp:

- rota planlayabilir,
- vardiya dağıtabilir,
- çizelgeleme yapabilir,
- kısıtlara göre en iyi kombinasyonu arayabilir.

OR-Tools da benzer işi yapar; fakat bunu binlerce hatta milyonlarca ihtimali sistemli biçimde tarayarak gerçekleştirir.

Bu projede OR-Tools, “hangi panelde hangi katman sırası kullanılmalı?” sorusuna cevap verir.

### 3.1.2 Teknik tanım

Google’ın resmi tanımına göre OR-Tools, kombinatoryal optimizasyon için hızlı ve taşınabilir bir açık kaynak araç takımıdır. Resmi sitede; araç rotalama, akış, tamsayılı/doğrusal programlama ve kısıt programlama problemleri için optimize edildiği belirtilir. Ayrıca CP-SAT solver, OR-Tools paketinin ödüllü bileşenlerinden biridir.

Bu proje açısından kritik nokta şudur:

- Problemimiz kesikli kararlar içerir.
- Kararların çoğu boolean/tamsayı seviyesindedir.
- Çok sayıda kural eşzamanlı çalışır.
- “Mutlak yasak” ve “tercih edilen kalite” aynı model içinde birlikte bulunur.

Bu yapı, OR-Tools CP-SAT için çok uygun bir problemdir.

### 3.1.3 Güncel sürüm bağlamı

Bu belge hazırlanırken doğrulanan güncel bağlam şöyledir:

- Google OR-Tools release notes sayfasında `v9.15` duyurusu yer almaktadır.
- PyPI üzerinde `ortools 9.15.6755` sürümü `14 Ocak 2026` tarihinde yayımlanmış ve “latest version” olarak görünmektedir.
- Aynı PyPI sayfasında Python gereksinimi `>=3.9` olarak belirtilmekte; sınıflandırıcılarda `3.9`, `3.10`, `3.11`, `3.12`, `3.13` ve `3.14` görünmektedir.

Bu projenin lokal seçimi olan `Python 3.14.3 + ortools 9.15.6755`, resmi paket bilgisiyle uyumludur.

## 3.2 Bu projede neden OR-Tools kullanıldı?

Alternatif yaklaşımlar düşünüldüğünde:

- elle yazılmış greedy algoritmalar,
- brute-force tarama,
- sadece puanlama yapıp rastgele üretim,
- klasik lineer programlama

bu problem için sınırlı kalır.

OR-Tools seçiminin pratik nedenleri:

1. Çok sayıda hard kuralı aynı anda modelleyebilmesi.
2. Soft kuralları objective ile doğal birleştirebilmesi.
3. Python’dan rahat kullanılabilmesi.
4. Callback ile ara çözümleri akıtabilmesi.
5. Worker, time limit ve seed parametreleriyle üretim kullanımına uyarlanabilmesi.
6. Açık kaynak olması nedeniyle uzun vadeli sürdürülebilirlik sağlaması.

## 3.3 CP-SAT nedir?

CP-SAT, OR-Tools içindeki constraint programming tabanlı tamsayılı optimizasyon solver’ıdır.

Resmi Python referansına göre `cp_model` modülü:

- `CpModel` ile model kurmaya,
- `CpSolver` ile çözmeye,
- `IntVar` ve `BoolVar` ile değişken tanımlamaya,
- `CpSolverSolutionCallback` ile ara çözümleri yakalamaya

izin verir.

Bu proje tam olarak bu yapıyı kullanır.

### 3.3.1 Basit anlatım

CP-SAT’i şöyle düşünebilirsiniz:

- Elinizde kurallarla dolu bir bulmaca var.
- “Şu hücrede şu olabilir, burada bu olamaz, bunlar eşit olmalı, bunlar yasak, bunlar tercih” diyorsunuz.
- Solver da, kuralların hepsine uyan ya da en az ihlal eden çözümü arıyor.

### 3.3.2 Teknik anlatım

CP-SAT, kesikli karar değişkenlerini SAT tabanlı arama, constraint propagation ve tamsayılı optimizasyon teknikleri ile birlikte çözer. Resmi CP-SAT-LP özetinde solver’ın:

- SAT solver üzerinde çalışan integral bir CP solver olduğu,
- Lazy Clause Generation kullandığı,
- SAT motoruna ek olarak simplex barındırdığı,
- çeşitli worker portföyleriyle paralel arama yaptığı,
- presolve, cuts, branching ve reduced-cost fixing gibi teknikleri kullandığı

anlatılır.

Başka bir ifadeyle, solver tek bir “zekâ” ile değil, birkaç güçlü tekniğin birleşimi ile çalışır.

## 3.4 Kısıt programlama veya optimizasyon mantığı nasıl çalışır?

### 3.4.1 Kavramsal akış

Bir optimizasyon problemi tipik olarak üç bileşenden oluşur:

1. Karar değişkenleri
2. Kısıtlar
3. Amaç fonksiyonu

Bu projede:

#### Karar değişkenleri

- satır açısı,
- panelin ilgili satırda aktif olup olmadığı,
- açı sayımları,
- ihlal/penalty yardımcı değişkenleri

vardır.

#### Kısıtlar

Örnek hard kısıtlar:

- hedef adetler tam tutmalı,
- panel sırası kalından inceye olmalı,
- lock verilen hücreler korunmalı,
- simetri istenirse ayna satırlar eşleşmeli.

#### Amaç fonksiyonu

Örnek soft hedefler:

- yüzey kalitesi daha iyi olsun,
- aynı açı blokları uzun olmasın,
- drop dağılımı daha düzenli olsun,
- disorientation daha dengeli olsun.

Bu durumda solver:

- önce mümkün bir çözüm olup olmadığını arar,
- sonra ceza puanını minimize eder.

### 3.4.2 Bu projedeki basitleştirilmiş objective modeli

```text
Minimize
  w_symmetry * symmetry_penalties
  + w_disorientation * disorientation_penalties
  + w_drop * drop_penalties
  + w_distribution * regular_distribution_penalties
  + ...
```

### 3.4.3 Projeye uyarlanmış pseudocode

```text
Model oluştur
Değişkenleri tanımla
Temel kısıtları ekle
Her aktif rule için:
    HARD ise yasaklayıcı kısıt ekle
    SOFT ise penalty terimleri üret
Objective = tüm penalty terimlerinin ağırlıklı toplamı
Solver parametrelerini ayarla
Çöz
Ara çözümler geldikçe UI'a gönder
Sonuçları raporla
```

## 3.5 Neden bu kadar hızlı ve performanslıdır?

Bu sorunun tek cümlelik cevabı yoktur. Hızın arkasında birkaç katman vardır.

### 3.5.1 Presolve

Solver, asıl aramaya başlamadan önce modeli sadeleştirir:

- gereksiz değişkenleri düşürür,
- çelişkileri erkenden yakalar,
- domain’leri daraltır,
- bazı lineer ifadeleri sıkıştırır.

Bu, büyük bir depoyu aramadan önce gereksiz rafları kaldırmaya benzer.

### 3.5.2 Constraint propagation

Bir karar verildiğinde, onun sonuçları otomatik yayılır.

Örnek:

- Bir satır `DROP` olduysa,
- daha ince panele doğru aynı satırda aktif katman geri gelemeyebilir,
- bazı açı sayıları artık zorunlu hale gelebilir.

Bu yayılım, solver’ın tüm kombinasyonları körlemesine denemesini engeller.

### 3.5.3 SAT tabanlı öğrenme

Lazy Clause Generation sayesinde solver, başarısız arama dallarından ders çıkarır. Bir kombinasyonun neden başarısız olduğunu öğrenip benzer hatalı kombinasyonlara tekrar girmemeye çalışır.

Bu, deneyimli bir planlayıcının “şu kombinasyon bu kuralla zaten çakışıyor” diyerek aynı hatayı tekrar etmemesine benzer.

### 3.5.4 Simplex ve lineer gevşetme

CP-SAT-LP özetine göre solver, SAT motorunun yanında simplex de kullanır. Bu sayede lineer yapıdan gelen bilgiler aramayı besler.

Bu, sadece “mantık bulmacası” çözmek değil, aynı zamanda “sayısal yönlendirme” almak demektir.

### 3.5.5 Paralel worker portföyü

Resmi CP-SAT-LP özetinde solver’ın farklı worker’lardan oluşan bir arama portföyü kullandığı belirtilir.

Anlamı:

- bazı worker’lar iyi bir feasible çözüm bulmaya odaklanır,
- bazıları bound iyileştirir,
- bazıları LNS veya local-search benzeri yollar dener,
- paralel koşularda birbirleriyle bilgi paylaşırlar.

Bu çeşitlilik, özellikle zor problemler için ciddi hız kazancı sağlar.

### 3.5.6 Proje içi modelleme kararları da hızı etkiler

Sadece OR-Tools hızlı olduğu için değil, proje modeli de akıllı kurulduğu için performans yüksektir:

- hard symmetry varsa half-laminate modelleme,
- staged solve,
- bazı kurallarda banded/strided implementasyon,
- gereksiz full-grid state’ten kaçınma,
- callback ile erken görünürlük,
- no-good ban ile çözüm çeşitlendirme

gibi kararlar model maliyetini düşürür.

## 3.6 Bu projede tanımlı kural aileleri ve pratik anlamları

Bu bölümde, rule set geliştiricilerinin sistemdeki kural mantığını kaybetmemesi için özet bir katalog verilmektedir.

| Kural | Tipik amaç | Yaygın kullanım modu | Dikkat edilmesi gereken nokta |
|---|---|---|---|
| `Symmetry` | Ayna istif düzeni | Genelde `HARD` | Parite ve target uyumu gerekir |
| `Balance` | `+45/-45` dengesini koruma | `HARD` veya `SOFT` | Target zaten dengesizse hard risklidir |
| `GeneralDisorientation` | Komşu ply açı farkını sınırlama | Çoğu zaman `SOFT` | `max_delta_deg` doğru seçilmelidir |
| `ExternalPlies` | Yüzey sıralamasını yönetme | `HARD` veya `SOFT` | `allowed_orders` net tanımlanmalıdır |
| `NoSurfaceDrop` | Yüzeyde drop yasaklama | Sıklıkla `HARD` | Yüksek `n_surface` modeli daraltır |
| `NoNearMidplaneDrop` | Orta düzlem yakınında drop koruması | `HARD`/`SOFT` | Simetri ile birlikte test edilmelidir |
| `MaxGrouping` | Aynı açının uzun blok olmasını sınırlama | `SOFT` veya zorunlu | Run-length maliyetini etkiler |
| `InterlaminarShear` | Özellikle `0/90` komşuluk riskini azaltma | `SOFT` veya `HARD` | Band mantığı doğru anlaşılmalı |
| `RegularDistribution` | Açıları laminate boyunca yaymak | `SOFT` | Strided mod daha ölçeklenirdir |
| `SameAngleAdjacency` | Uzun aynı-açı serilerini azaltma | `SOFT` | `banded_lexi` büyük problemlerde daha verimli |
| `DropOffUniform` | Drop önünü daha düzenli yapmak | `SOFT` | Heuristik kalite kuralıdır |
| `DropOffPackage` | Drop paketlenmesini azaltmak | `SOFT` | Ağırlık fazla olursa başka hedefleri bastırır |
| `DropOffPairing` | Drop eşleşme kalitesini artırmak | `SOFT` | Panel geçişleri ile birlikte değerlendirilmeli |
| `DropOffSymmetry` | Drop düzeninde simetri hissi | `SOFT` | Simetri kuralıyla karıştırılmamalı |
| `DropOffStrategy` | FAST/SAWTOOTH vb. stratejiler | `SOFT` | Legacy alias’lara dikkat |
| `OrientationPercentage` | Açı oranlarını sınırda tutmak | `SOFT` veya validation | Grup bazlı yüzde mantığı kullanır |
| `LateralBending` | Belirli açıları yüzeye yakın tercih etme | `SOFT` | Fiziksel yorum iyi anlaşılmalı |
| `Coupling` | Uygun angle eşleşmelerini teşvik etme | `SOFT` | Domain bilgisi gerektirir |
| `BucklingPlacement` | Belirli açıların konum tercihleri | `SOFT` | Aşırı ağırlıkla başka hedefleri gömebilir |

## 3.7 Constraint tanımlarken yazılımcı neye dikkat etmelidir?

### 3.7.1 Önce iş kuralını doğal dille yazın

Yanlış yaklaşım:

- “Direkt kod yazarım, sonra ne yaptığını anlarım.”

Doğru yaklaşım:

- “Bu kural tam olarak neyi yasaklıyor?”
- “Hangi durumda ihlal sayılıyor?”
- “İhlal sayısı mı önemli, şiddeti mi?”
- “Bu gerçekten hard mı, yoksa pahalı ama tolere edilebilir mi?”

### 3.7.2 Rule’ın kapsamını belirleyin

Kural:

- satır bazlı mı,
- panel bazlı mı,
- komşuluk bazlı mı,
- yüzey/mid-plane bazlı mı,
- tüm çözüm dağılımını ilgilendiren global bir kural mı

önce bu açıdan sınıflandırılmalıdır.

### 3.7.3 Model maliyetini baştan düşünün

Bir kural doğru olabilir ama pahalı olabilir.

Örnek kararlar:

- her satırda kontrol mü yapılacak,
- stride ile checkpoint mi alınacak,
- sadece top/bottom band mı incelenecek,
- boolean yardımcı değişken sayısı ne kadar artacak?

### 3.7.4 Ceza büyüklüğünün diğer kuralları ezmesini önleyin

Bir soft kuralın ağırlığı o kadar büyük olabilir ki diğer bütün kalite hedeflerini anlamsızlaştırır.

Bu yüzden:

- weight tuning benchmark ile yapılmalı,
- mümkünse upper bound düşünülmeli,
- lexicographic öncelik gerçekten isteniyorsa açıkça modellenmelidir.

## 3.8 Örnek constraint/pseudocode senaryoları

### 3.8.1 Simetri kuralı

İş cümlesi:

> “Üst yarıda ne varsa alt yarıda aynısı olsun.”

Pseudocode:

```text
for each row r in top_half:
    mirror = mirrored_row(r)
    angle[r] == angle[mirror]
    for each panel p:
        active[r,p] == active[mirror,p]
```

### 3.8.2 Yüzeyde drop olmasın

İş cümlesi:

> “İlk iki yüzey ply bölgesinde katman düşmesine izin verme.”

Pseudocode:

```text
for each surface_row r in first_n_rows:
    for each panel p:
        active[r,p] == 1
```

### 3.8.3 Genel disorientation

İş cümlesi:

> “Ardışık aktif ply açıları arasındaki değişim 45 dereceden büyük olmasın.”

Pseudocode:

```text
for each panel p:
    for each adjacent active ply pair (i, j):
        if delta(angle[i], angle[j]) > 45:
            violation += 1
```

### 3.8.4 Drop-off stratejisi

İş cümlesi:

> “Drop cephesinin paketlenmesini azalt, yüzeyden uzaklaştır, mümkünse sawtooth davranışı teşvik et.”

Pseudocode:

```text
penalty = 0
penalty += package_penalty
penalty += surface_guard_penalty
if strategy == SAWTOOTH:
    penalty += valley_count_penalty
    penalty += valley_depth_penalty
```

### 3.8.5 Aynı çözümü tekrar yasaklama

İş cümlesi:

> “Bir sonraki LIVE koşusunda öncekinin birebir aynısını tekrar bulma.”

Pseudocode:

```text
ban = exact_assignment(previous_best_solution)
AddBoolOr([
    angle_0 != ban.angle_0,
    angle_1 != ban.angle_1,
    ...
    active_0_0 != ban.active_0_0,
    ...
])
```

## 3.9 Projeye özel minimum örnek model

Aşağıdaki örnek, proje API mantığını özetler:

```python
from sst.api.basic_mode_service import solve_basic_mode

request = {
    "panels": [
        {"name": "P1", "count0": 6, "count90": 6, "count45": 4, "countm45": 4},
        {"name": "P2", "count0": 4, "count90": 4, "count45": 2, "countm45": 2},
    ],
    "rules": [
        {"name": "Symmetry", "enabled": True, "mode": "HARD", "weight": 1, "params": {}},
        {"name": "GeneralDisorientation", "enabled": True, "mode": "SOFT", "weight": 200,
         "params": {"max_delta_deg": 45}},
        {"name": "NoSurfaceDrop", "enabled": True, "mode": "HARD", "weight": 5,
         "params": {"n_surface": 2, "profile": "linear"}},
    ],
    "drop_off": {
        "enabled": True,
        "strategy_id": "FAST",
        "weight": 10,
        "params": {"surface_guard_rows": 2}
    },
    "solve": {
        "mode": "timed",
        "total_time_budget_s": 30.0,
        "slice_time_s": 1.0,
        "deterministic": True,
        "num_search_workers": 1,
        "random_seed": 7,
    },
}

response = solve_basic_mode(request)
payload = response.to_dict()
```

Bu örnek geliştiriciye şunu anlatır:

- tüm iş mantığı veri odaklıdır,
- kurallar JSON ile yapılandırılır,
- solve modu da request seviyesinde tanımlanır,
- sonuç UI olmadan da programatik alınabilir.

---

## Operasyonel Riskler ve Bilinen Kritik Notlar

### 1. Python interpreter kritik önkoşuldur

Bu repo üzerinde yapılan doğrulamada:

- sistemdeki `python` komutu `Python 3.13.5` olarak bulunmuştur,
- bu interpreter ile OR-Tools import aşamasında `Bus error` görülmüştür,
- repo içindeki `./.venv/bin/python` ise `Python 3.14.3` ve `ortools 9.15.6755` ile sorunsuz çalışmıştır.

Bu nedenle kurumsal handover notu açık olmalıdır:

> Bu proje için standart çalışma interpreter’ı `./.venv/bin/python` olmalıdır.

### 2. Basic Mode şu anda EXACT counts semantiği ile çalışır

Bu, kullanıcı hedeflerinin “tam adet” olduğu anlamına gelir. Gelecekte sparse veya daha serbest semantik eklenirse validation, API ve UI birlikte ele alınmalıdır.

### 3. Determinism ve hız arasında doğal trade-off vardır

- Tek worker + sabit seed: daha tekrarlanabilir
- Çok worker: çoğu zaman daha hızlı ama daha değişken

### 4. Bazı kurallar kalite heuristiğidir, sert mühendislik şartı değildir

Özellikle:

- `SameAngleAdjacency`
- `RegularDistribution`
- bazı `DropOff*` stratejileri

iş kuralı değil kalite/estetik/üretim rahatlığı heuristiği olarak yorumlanmalıdır.

### 5. Tuning değişiklikleri benchmark olmadan üretime alınmamalıdır

CP-SAT parametreleri ve rule weight değişiklikleri her problem sınıfında aynı sonucu vermez. Bu nedenle:

- önce benchmark,
- sonra karşılaştırmalı kalite kapısı,
- en son üretime alma

yaklaşımı izlenmelidir.

---


## Son Söz

Bu proje, yalnızca “çözüm bulan bir solver” değil; aynı zamanda kuralları açıklanabilir hale getiren, sonuçları raporlayan ve iteratif mühendislik çalışmasını hızlandıran bir karar destek sistemidir.

Projeyi devralan kişinin temel başarısı şuna bağlıdır:

- önce veri modelini,
- sonra hard/soft rule ayrımını,
- sonra staged solve yaklaşımını,
- en son OR-Tools tuning detaylarını

anlamasına.

Bu sıraya uyulduğunda kod tabanı yönetilebilir, geliştirilebilir ve kurumsal hafıza kaybı olmadan sürdürülebilir hale gelir.
