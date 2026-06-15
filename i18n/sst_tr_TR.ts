<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="tr_TR">
<context>
    <name></name>
    <message>
        <source>Unknown tool value: {value}</source>
        <translation type="vanished">Bilinmeyen boya aracı değeri: {value}</translation>
    </message>
    <message>
        <source>Explicit paint data must be a list.</source>
        <translation type="vanished">Elle boyanan hücre verisi bir liste olmalıdır.</translation>
    </message>
    <message>
        <source>Explicit paint entry {index} must be an object.</source>
        <translation type="vanished">Açık boya girişi {index} bir nesne olmalıdır.</translation>
    </message>
    <message>
        <source>Explicit paint entry {index} must include non-negative row/panel.</source>
        <translation type="vanished">Açık boya girişi {index}, negatif olmayan satır/panel içermelidir.</translation>
    </message>
    <message>
        <source>Explicit paint entry {index} is out of bounds: row={row}, panel={panel}.</source>
        <translation type="vanished">Açık boya girişi {index} sınırların dışında: satır={row}, panel={panel}.</translation>
    </message>
    <message>
        <source>Conflicting explicit paint at row={row}, panel={panel}: {existing} vs {token}.</source>
        <translation type="vanished">Satır={row}, panel={panel}&apos;de açık boya çakışıyor: {existing} ve {token}.</translation>
    </message>
    <message>
        <source>Paint conflict at row={row}, panel={panel}: {current} vs {value}.</source>
        <translation type="vanished">Satır={row}, panel={panel}&apos;deki boya çakışması: {current} ve {value}.</translation>
    </message>
    <message>
        <source>Panel {panel}: forced active plies {forced_active} exceeds thickness {thickness}.</source>
        <translation type="vanished">Panel {panel}: zorlamalı aktif katlar {forced_active}, {thickness} kalınlığını aşıyor.</translation>
    </message>
    <message>
        <source>Panel {panel}: remaining capacity {capacity} is below thickness {thickness}.</source>
        <translation type="vanished">Panel {panel}: kalan kapasite {capacity}, {thickness} kalınlığının altındadır.</translation>
    </message>
    <message>
        <source>Panel {panel}: forced {angle} count {used} exceeds target {target}.</source>
        <translation type="vanished">Panel {panel}: zorunlu {angle} sayımı {used}, hedef {target}&apos;yi aşıyor.</translation>
    </message>
    <message>
        <source>Hard symmetry conflict at panel {panel}, rows {row_a}/{row_b}: {left} vs {right}.</source>
        <translation type="vanished">{panel} panelinde sert simetri çakışması, {row_a}/{row_b} satırları: {left} ve {right}.</translation>
    </message>
</context>
<context>
    <name>AbdReportDialog</name>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="271"/>
        <source>ABD Report</source>
        <translation>ABD Raporu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="300"/>
        <source>Laminate Stiffness Dashboard</source>
        <translation>Laminat Rijitlik Panosu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="306"/>
        <source>Panel-level final [A], [B], [D], [ABD] and ply-level Q̄, ΔA^(k), ΔB^(k), ΔD^(k), and cumulative [ABD] are shown together for the selected solution.</source>
        <translation>Seçilen çözüm için panel düzeyindeki nihai [A], [B], [D], [ABD] matrisleri ile kat bazındaki Q̄, ΔA^(k), ΔB^(k), ΔD^(k) ve kümülatif [ABD] birlikte gösterilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="337"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="417"/>
        <source>Panels</source>
        <translation>Paneller</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="338"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="527"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="621"/>
        <source>Ply Contributions</source>
        <translation>Kat Katkıları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="339"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="695"/>
        <source>Material Cards</source>
        <translation>Malzeme Kartları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="340"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="674"/>
        <source>Warnings</source>
        <translation>Uyarılar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="356"/>
        <source>Export JSON</source>
        <translation>JSON&apos;u dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="359"/>
        <source>Export CSV</source>
        <translation>CSV&apos;yi dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="403"/>
        <source>Select a panel. The right side shows the final laminate relation [N M]&lt;sup&gt;T&lt;/sup&gt; = [ABD][ε&lt;sup&gt;0&lt;/sup&gt; κ]&lt;sup&gt;T&lt;/sup&gt;, split into [A], [B], [D], and the combined [ABD] matrix.</source>
        <translation>Bir panel seçin. Sağ tarafta [N M]&lt;sup&gt;T&lt;/sup&gt; = [ABD][ε&lt;sup&gt;0&lt;/sup&gt; κ]&lt;sup&gt;T&lt;/sup&gt; laminat ilişkisi, [A], [B], [D] blokları ve birleşik [ABD] matrisiyle birlikte gösterilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="418"/>
        <source>Select the panel-level stiffness summary and resolved material scope.</source>
        <translation>Panel düzeyinde sertlik özetini ve çözümlenen malzeme kapsamını seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="422"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="532"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="554"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="723"/>
        <source>Panel</source>
        <translation>Panel</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="423"/>
        <source>n</source>
        <translation>n</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="424"/>
        <source>h</source>
        <translation>h</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="425"/>
        <source>Cards</source>
        <translation>Kartlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="442"/>
        <source>Selected Panel</source>
        <translation>Seçilen Panel</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="443"/>
        <source>Active Plies</source>
        <translation>Aktif Katlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="444"/>
        <source>Thickness h</source>
        <translation>Kalınlık h</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="445"/>
        <source>Resolved Cards</source>
        <translation>Çözümlenen Kartlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="453"/>
        <source>Laminate Interpretation</source>
        <translation>Laminat Yorumu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="454"/>
        <source>Mathematical meaning and resolved material precedence.</source>
        <translation>Matematiksel anlamı ve çözümlenen malzeme önceliğini gösterir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="462"/>
        <source>Extensional Stiffness</source>
        <translation>Uzama Rijitliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="464"/>
        <source>[N] = [A] ε&lt;sup&gt;0&lt;/sup&gt; + [B] κ</source>
        <translation>[N] = [A] ε&lt;sup&gt;0&lt;/sup&gt; + [B] κ</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="469"/>
        <source>Coupling Stiffness</source>
        <translation>Bağlaşım Rijitliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="471"/>
        <source>Extension-bending coupling; generally non-zero for unsymmetric stacks.</source>
        <translation>Uzama-bükülme bağlaşımıdır; simetrik olmayan dizilimlerde genellikle sıfır olmaz.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="476"/>
        <source>Bending Stiffness</source>
        <translation>Eğilme Rijitliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="478"/>
        <source>[M] = [B] ε&lt;sup&gt;0&lt;/sup&gt; + [D] κ</source>
        <translation>[M] = [B] ε&lt;sup&gt;0&lt;/sup&gt; + [D] κ</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="488"/>
        <source>Combined Laminate Matrix</source>
        <translation>Birleşik Laminat Matrisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="491"/>
        <source>Rows follow generalized force resultants; columns follow mid-plane strains and curvatures.</source>
        <translation>Satırlar genelleştirilmiş kuvvet bileşenlerini, sütunlar ise orta düzlem şekil değiştirmelerini ve eğrilikleri izler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="503"/>
        <source>Panel Summary</source>
        <translation>Panel Özeti</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="513"/>
        <source>Select a ply. The right side shows transformed reduced stiffness Q̄&lt;sup&gt;(k)&lt;/sup&gt;, ply contributions ΔA&lt;sup&gt;(k)&lt;/sup&gt;, ΔB&lt;sup&gt;(k)&lt;/sup&gt;, ΔD&lt;sup&gt;(k)&lt;/sup&gt;, and cumulative [ABD]&lt;sup&gt;(1..k)&lt;/sup&gt; after that ply.</source>
        <translation>Bir kat seçin. Sağ tarafta dönüştürülmüş indirgenmiş rijitlik Q̄&lt;sup&gt;(k)&lt;/sup&gt;, kat katkıları ΔA&lt;sup&gt;(k)&lt;/sup&gt;, ΔB&lt;sup&gt;(k)&lt;/sup&gt;, ΔD&lt;sup&gt;(k)&lt;/sup&gt; ve bu kat eklendikten sonraki kümülatif [ABD]&lt;sup&gt;(1..k)&lt;/sup&gt; gösterilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="528"/>
        <source>Contribution list in active top-to-bottom ply order.</source>
        <translation>Katkı listesi, aktif katların yukarıdan aşağıya sırasına göre verilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="533"/>
        <source>k</source>
        <translation>k</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="534"/>
        <source>θ</source>
        <translation>θ</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="535"/>
        <source>Card</source>
        <translation>Kart</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="536"/>
        <source>t(k)</source>
        <translation>t(k)</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="537"/>
        <source>zmid</source>
        <translation>zmid</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="555"/>
        <source>Ply k</source>
        <translation>Kat k</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="556"/>
        <source>Angle θ(k)</source>
        <translation>Açı θ(k)</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="557"/>
        <source>Resolved Material</source>
        <translation>Çözümlenen Malzeme</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="565"/>
        <source>Coordinate System And Ply Mapping</source>
        <translation>Koordinat Sistemi ve Kat Eşlemesi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="566"/>
        <source>z = 0 at the panel mid-plane; k follows active ply order top → bottom.</source>
        <translation>z = 0 panelin orta düzlemindedir; k, aktif katları üstten alta doğru izler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="574"/>
        <source>Transformed Lamina Stiffness</source>
        <translation>Dönüştürülmüş Lamina Rijitliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="576"/>
        <source>σ&lt;sup&gt;(k)&lt;/sup&gt; = Q̄&lt;sup&gt;(k)&lt;/sup&gt; ε&lt;sup&gt;(k)&lt;/sup&gt;</source>
        <translation>σ&lt;sup&gt;(k)&lt;/sup&gt; = Q̄&lt;sup&gt;(k)&lt;/sup&gt; ε&lt;sup&gt;(k)&lt;/sup&gt;</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="581"/>
        <source>Ply Extensional Contribution</source>
        <translation>Katın Uzama Katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="583"/>
        <source>A = Σ ΔA&lt;sup&gt;(k)&lt;/sup&gt;</source>
        <translation>A = Σ ΔA&lt;sup&gt;(k)&lt;/sup&gt;</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="588"/>
        <source>Ply Coupling Contribution</source>
        <translation>Katın Bağlaşım Katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="590"/>
        <source>B = Σ ΔB&lt;sup&gt;(k)&lt;/sup&gt;</source>
        <translation>B = Σ ΔB&lt;sup&gt;(k)&lt;/sup&gt;</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="595"/>
        <source>Ply Bending Contribution</source>
        <translation>Katın Eğilme Katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="597"/>
        <source>D = Σ ΔD&lt;sup&gt;(k)&lt;/sup&gt;</source>
        <translation>D = Σ ΔD&lt;sup&gt;(k)&lt;/sup&gt;</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="608"/>
        <source>Cumulative Laminate Matrix After Ply k</source>
        <translation>k Katından Sonraki Kümülatif Laminat Matrisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="610"/>
        <source>This is the cumulative laminate stiffness state after the selected ply is added.</source>
        <translation>Bu görünüm, seçilen kat eklendikten sonraki kümülatif laminat rijitliği durumunu gösterir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="642"/>
        <source>This tab shows material cards, resolved overrides, display units, and the exact mapping between mathematical notation and UI/export field names.</source>
        <translation>Bu sekme, malzeme kartlarını, çözümlenmiş geçersiz kılmaları, görüntüleme birimlerini ve matematiksel gösterim ile kullanıcı arayüzü/dışa aktarma alanı adları arasındaki tam eşlemeyi gösterir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="653"/>
        <source>Display Units</source>
        <translation>Görüntüleme Birimleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="654"/>
        <source>Global Default</source>
        <translation>Genel Varsayılan</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="655"/>
        <source>Panel Overrides</source>
        <translation>Panel Geçersiz Kılmaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="656"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="726"/>
        <source>Ply Overrides</source>
        <translation>Kat Geçersiz Kılmaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="668"/>
        <source>Units And Matrix Order</source>
        <translation>Birimler ve Matris Sıralaması</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="669"/>
        <source>Display units and exact row/column conventions.</source>
        <translation>Görüntüleme birimleri ve kesin satır/sütun düzeni.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="675"/>
        <source>Physical thickness order and other ABD diagnostics.</source>
        <translation>Fiziksel kalınlık sırası ve diğer ABD tanıları.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="681"/>
        <source>Symbol Map</source>
        <translation>Sembol Haritası</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="682"/>
        <source>Exact mapping between mathematical notation and UI/export keys.</source>
        <translation>Matematiksel gösterim ve kullanıcı arayüzü/dışa aktarma anahtarları arasında tam eşleme.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="685"/>
        <source>Notation</source>
        <translation>Gösterim</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="685"/>
        <source>Export Key</source>
        <translation>Dışa Aktarım Anahtarı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="685"/>
        <source>Meaning</source>
        <translation>Anlam</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="696"/>
        <source>UD lamina properties and ply thickness values.</source>
        <translation>UD lamina özellikleri ve kat kalınlığı değerleri.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="700"/>
        <source>ID</source>
        <translation>İD</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="701"/>
        <source>Name</source>
        <translation>Ad</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="702"/>
        <source>E1</source>
        <translation>E1</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="703"/>
        <source>E2</source>
        <translation>E2</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="704"/>
        <source>G12</source>
        <translation>G12</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="705"/>
        <source>ν12</source>
        <translation>ν12</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="706"/>
        <source>tply</source>
        <translation>tply</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="718"/>
        <source>Resolved Panel Material Scope</source>
        <translation>Çözümlenen Panel Malzeme Kapsamı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="719"/>
        <source>Precedence: ply override &gt; panel override &gt; global default.</source>
        <translation>Öncelik sırası: kat geçersiz kılma &gt; panel geçersiz kılma &gt; genel varsayılan.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="724"/>
        <source>Base</source>
        <translation>Temel</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="725"/>
        <source>Panel Override</source>
        <translation>Panel Geçersiz Kılma</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="727"/>
        <source>Cards Used</source>
        <translation>Kullanılan Kartlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="739"/>
        <source>Materials &amp; Units</source>
        <translation>Malzemeler &amp; Birimler</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="750"/>
        <source>Signature: {sig}</source>
        <translation>İmza: {sig}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="754"/>
        <source>Units: Q̄ {qbar}  |  h {thickness}</source>
        <translation>Birimler: Q̄ {qbar} |  h {thickness}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="761"/>
        <source>Active panel reports</source>
        <translation>Aktif panel raporları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="763"/>
        <source>Per-ply contribution entries</source>
        <translation>Kat başına katkı girişleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="765"/>
        <source>Material cards in this solve context</source>
        <translation>Bu çözüm bağlamında malzeme kartları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="767"/>
        <source>0 means the ABD post-process is clean</source>
        <translation>0, ABD işleminin temiz olduğu anlamına gelir</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="818"/>
        <source>{modulus} / {length}</source>
        <translation>{modulus} / {length}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="823"/>
        <source>Input display base units</source>
        <translation>Girdi ekranının temel birimleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="829"/>
        <source>Global default card</source>
        <translation>Genel varsayılan kart</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="840"/>
        <source>Panels with explicit override</source>
        <translation>Açık geçersiz kılma tanımlı paneller</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="842"/>
        <source>Resolved ply-level overrides</source>
        <translation>Çözümlenen kat düzeyi geçersiz kılmaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="846"/>
        <source>&lt;b&gt;Display units&lt;/b&gt;&lt;br&gt;Q̄ → {qbar}&lt;br&gt;t&lt;sup&gt;(k)&lt;/sup&gt;, h, z → {thickness}&lt;br&gt;A → {a}&lt;br&gt;B → {b}&lt;br&gt;D → {d}&lt;br&gt;&lt;br&gt;&lt;b&gt;Matrix order&lt;/b&gt;&lt;br&gt;Reduced 3×3 order: (x, y, xy)&lt;br&gt;[ABD] row order: (Nₓ, Nᵧ, Nₓᵧ, Mₓ, Mᵧ, Mₓᵧ)&lt;br&gt;[ABD] column order: (εₓ⁰, εᵧ⁰, γₓᵧ⁰, κₓ, κᵧ, κₓᵧ)</source>
        <translation>&lt;b&gt;Görüntüleme birimleri&lt;/b&gt;&lt;br&gt;Q̄ → {qbar}&lt;br&gt;t&lt;sup&gt;(k)&lt;/sup&gt;, h, z → {thickness}&lt;br&gt;A → {a}&lt;br&gt;B → {b}&lt;br&gt;D → {d}&lt;br&gt;&lt;br&gt;&lt;b&gt;Matris sırası&lt;/b&gt;&lt;br&gt;İndirgenmiş 3×3 sırası: (x, y, xy)&lt;br&gt;[ABD] satır sırası: (Nₓ, Nᵧ, Nₓᵧ, Mₓ, Mᵧ, Mₓᵧ)&lt;br&gt;[ABD] sütun sırası: (εₓ⁰, εᵧ⁰, γₓᵧ⁰, κₓ, κᵧ, κₓᵧ)</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="866"/>
        <source>Review recommended before certification use.</source>
        <translation>Sertifikasyon amacıyla kullanmadan önce gözden geçirilmesi önerilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="872"/>
        <source>No ABD warnings generated.</source>
        <translation>ABD için herhangi bir uyarı üretilmedi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="873"/>
        <source>&lt;b&gt;Status&lt;/b&gt;&lt;br&gt;No ABD warnings.</source>
        <translation>&lt;b&gt;Durum&lt;/b&gt;&lt;br&gt;ABD uyarısı yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="877"/>
        <source>Transformed reduced stiffness of ply k</source>
        <translation>k katının dönüştürülmüş indirgenmiş rijitliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="878"/>
        <source>Ply k contribution to extensional stiffness</source>
        <translation>k katının uzama rijitliğine katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="879"/>
        <source>Ply k contribution to extension-bending coupling</source>
        <translation>k katının uzama-bükülme bağlaşımına katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="880"/>
        <source>Ply k contribution to bending stiffness</source>
        <translation>k katının eğilme rijitliğine katkısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="881"/>
        <source>Cumulative laminate matrix after ply k</source>
        <translation>k katından sonraki kümülatif laminat matrisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="882"/>
        <source>Ply orientation angle in degrees</source>
        <translation>Derece cinsinden kat yönlendirme açısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="883"/>
        <source>Panel total physical thickness</source>
        <translation>Panel toplam fiziksel kalınlığı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="884"/>
        <source>Active ply count in the selected panel</source>
        <translation>Seçilen paneldeki aktif kat sayısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="885"/>
        <source>Top, mid and bottom coordinates of ply k</source>
        <translation>k katının üst, orta ve alt koordinatları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="941"/>
        <source>Selected panel name</source>
        <translation>Seçilen panel adı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="943"/>
        <source>n = active ply count</source>
        <translation>n = aktif kat sayısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="946"/>
        <source>h [{unit}]</source>
        <translation>h [{unit}]</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="949"/>
        <source>Cards after precedence resolution</source>
        <translation>Öncelik çözümlemesinden sonra kullanılan kartlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="953"/>
        <source>&lt;b&gt;Material precedence&lt;/b&gt;&lt;br&gt;Global default: &lt;b&gt;{base}&lt;/b&gt;&lt;br&gt;Panel override: &lt;b&gt;{panel_override}&lt;/b&gt;&lt;br&gt;Ply overrides inside panel: &lt;b&gt;{ply_override_count}&lt;/b&gt;&lt;br&gt;Cards actually used: &lt;b&gt;{cards_used}&lt;/b&gt;&lt;br&gt;&lt;br&gt;&lt;b&gt;Laminate relation&lt;/b&gt;&lt;br&gt;[N M]&lt;sup&gt;T&lt;/sup&gt; = [ABD][ε&lt;sup&gt;0&lt;/sup&gt; κ]&lt;sup&gt;T&lt;/sup&gt;&lt;br&gt;A = extensional stiffness, B = extension-bending coupling, D = bending stiffness.</source>
        <translation>&lt;b&gt;Malzeme önceliği&lt;/b&gt;&lt;br&gt;Genel varsayılan: &lt;b&gt;{base}&lt;/b&gt;&lt;br&gt;Panel geçersiz kılma: &lt;b&gt;{panel_override}&lt;/b&gt;&lt;br&gt;Panel içi kat geçersiz kılmaları: &lt;b&gt;{ply_override_count}&lt;/b&gt;&lt;br&gt;Gerçekte kullanılan kartlar: &lt;b&gt;{cards_used}&lt;/b&gt;&lt;br&gt;&lt;br&gt;&lt;b&gt;Laminat ilişkisi&lt;/b&gt;&lt;br&gt;[N M]&lt;sup&gt;T&lt;/sup&gt; = [ABD][ε&lt;sup&gt;0&lt;/sup&gt; κ]&lt;sup&gt;T&lt;/sup&gt;&lt;br&gt;A = uzama rijitliği, B = uzama-bükülme bağlaşımı, D = eğilme rijitliği.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="973"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1031"/>
        <source>[A|B|D] blocks use {a}, {b}, {d}</source>
        <translation>[A|B|D] blokları {a}, {b}, {d}&apos;yi kullanır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="998"/>
        <source>Panel owning this active ply</source>
        <translation>Bu aktif katın sahibi olan panel</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1000"/>
        <source>k counted top → bottom</source>
        <translation>k üst → alt sayıldı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1002"/>
        <source>θ(k) in degrees</source>
        <translation>θ(k) derece olarak</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1004"/>
        <source>Resolved material card</source>
        <translation>Çözümlenen malzeme kartı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1008"/>
        <source>&lt;b&gt;Coordinate mapping&lt;/b&gt;&lt;br&gt;t&lt;sup&gt;(k)&lt;/sup&gt; = &lt;b&gt;{thickness}&lt;/b&gt; [{thickness_unit}]&lt;br&gt;z&lt;sub&gt;k&lt;/sub&gt; = &lt;b&gt;{z_top}&lt;/b&gt; [{z_unit}]&lt;br&gt;z&lt;sub&gt;mid&lt;/sub&gt; = &lt;b&gt;{z_mid}&lt;/b&gt; [{z_unit}]&lt;br&gt;z&lt;sub&gt;k-1&lt;/sub&gt; = &lt;b&gt;{z_bottom}&lt;/b&gt; [{z_unit}]&lt;br&gt;&lt;br&gt;&lt;b&gt;Interpretation&lt;/b&gt;&lt;br&gt;z = 0 at the laminate mid-plane. Positive z points toward the top surface. The stiffness contribution values for this ply are computed using exact thickness integration.</source>
        <translation>&lt;b&gt;Koordinat eşlemesi&lt;/b&gt;&lt;br&gt;t&lt;sup&gt;(k)&lt;/sup&gt; = &lt;b&gt;{thickness}&lt;/b&gt; [{thickness_unit}]&lt;br&gt;z&lt;sub&gt;k&lt;/sub&gt; = &lt;b&gt;{z_top}&lt;/b&gt; [{z_unit}]&lt;br&gt;z&lt;sub&gt;mid&lt;/sub&gt; = &lt;b&gt;{z_mid}&lt;/b&gt; [{z_unit}]&lt;br&gt;z&lt;sub&gt;k-1&lt;/sub&gt; = &lt;b&gt;{z_bottom}&lt;/b&gt; [{z_unit}]&lt;br&gt;&lt;br&gt;&lt;b&gt;Yorum&lt;/b&gt;&lt;br&gt;z = 0 laminatın orta düzlemindedir. Pozitif z, üst yüzeye doğru yönelir. Bu katın rijitlik katkıları tam kalınlık integrasyonu ile hesaplanır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1237"/>
        <source>Export ABD JSON</source>
        <translation>ABD JSON&apos;u dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1239"/>
        <source>JSON Files (*.json)</source>
        <translation>JSON Dosyaları (*.json)</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1247"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1265"/>
        <source>Export Successful</source>
        <translation>Dışa Aktarma Başarılı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1248"/>
        <source>ABD JSON exported to {path}</source>
        <translation>ABD JSON şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1253"/>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1273"/>
        <source>Export Failed</source>
        <translation>Dışa Aktarma Başarısız</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1254"/>
        <source>Failed to export ABD JSON: {error}</source>
        <translation>ABD JSON dışa aktarılamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1258"/>
        <source>Export ABD CSV</source>
        <translation>ABD CSV&apos;sini dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1266"/>
        <source>ABD CSV exported to {path}</source>
        <translation>ABD CSV {path}&apos;ye aktarıldı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/abd_report_dialog.py" line="1274"/>
        <source>Failed to export ABD CSV: {error}</source>
        <translation>ABD CSV dosyası dışa aktarılamadı: {error}</translation>
    </message>
</context>
<context>
    <name>BasicModePanel</name>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="849"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1675"/>
        <source>Basic Mode Inputs</source>
        <translation>Temel Mod Girişleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="857"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1676"/>
        <source>Number of Panels:</source>
        <translation>Panel Sayısı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="870"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1677"/>
        <source>Configure Panels...</source>
        <translation>Panelleri Yapılandır...</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="874"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1678"/>
        <source>Configure Paint Grid...</source>
        <translation>Boya Izgarasını Yapılandır...</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="878"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1679"/>
        <source>Material Setup...</source>
        <translation>Malzeme Kurulumu...</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="899"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1680"/>
        <source>Validation</source>
        <translation>Doğrulama</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="904"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1684"/>
        <source>Panel Order:</source>
        <translation>Panel Sırası:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="907"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1688"/>
        <source>Symmetry Parity:</source>
        <translation>Simetri Paritesi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="910"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1692"/>
        <source>Balance:</source>
        <translation>Denge:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="914"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1696"/>
        <source>0° / ±45° / 90° Ratio:</source>
        <translation>0° / ±45° / 90° Oranı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="918"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1700"/>
        <source>Paint Locks:</source>
        <translation>Boya Kilitleri:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="922"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1704"/>
        <source>Materials:</source>
        <translation>Malzemeler:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1042"/>
        <source>Paint Grid</source>
        <translation>Boya Izgarası</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1043"/>
        <source>Configure valid panels before using the paint grid.</source>
        <translation>Boya ızgarasını kullanmadan önce geçerli panelleri yapılandırın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1080"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1623"/>
        <source>No panels configured</source>
        <translation>Hiçbir panel yapılandırılmadı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1081"/>
        <source>No paint locks</source>
        <translation>Boya kilidi yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1082"/>
        <source>No material setup</source>
        <translation>Malzeme kurulumu yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1090"/>
        <source>{name}: T={total} (0:{count0} +45:{count45} -45:{countm45} 90:{count90}) | Ratio 0/±45/90={ratio}</source>
        <translation>{name}: T={total} (0:{count0} +45:{count45} -45:{countm45} 90:{count90}) | Oran 0/±45/90={ratio}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1136"/>
        <source>Paint Grid Reset</source>
        <translation>Boya Izgarasını Sıfırla</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1138"/>
        <source>Panel count/thickness changed. Existing paint locks were cleared to keep dimensions valid.</source>
        <translation>Panel sayısı/kalınlığı değişti. Boyutları geçerli tutmak için mevcut boya kilitleri temizlendi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1212"/>
        <source>Paint locks: {lock_count} (explicit {explicit_count}) - Invalid: {message}</source>
        <translation>Boya kilitleri: {lock_count} (elle tanımlı {explicit_count}) - Geçersiz: {message}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1221"/>
        <source>Paint locks: {lock_count} (explicit {explicit_count})</source>
        <translation>Boya kilitleri: {lock_count} (elle tanımlı {explicit_count})</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1245"/>
        <source>Materials: {card_count} card(s), global={global_card}, panel overrides={panel_count}, ply overrides={ply_count}</source>
        <translation>Malzemeler: {card_count} kart(lar), genel={global_card}, panel geçersiz kılmaları={panel_count}, kat geçersiz kılmaları={ply_count}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1321"/>
        <source>Counts mismatch</source>
        <translation>Sayım uyuşmazlığı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1334"/>
        <source>Active ({count} locks)</source>
        <translation>Etkin ({count} kilit)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1342"/>
        <source>No locks</source>
        <translation>Kilit yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1349"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1358"/>
        <source>✓ OK</source>
        <translation>✓ Tamam</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1352"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1365"/>
        <source>✗ Error</source>
        <translation>✗ Hata</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1361"/>
        <source>⚠ Warning</source>
        <translation>⚠ Uyarı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1369"/>
        <source>N/A</source>
        <translation>Yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1396"/>
        <source>
Additional panels: {panels}</source>
        <translation>Ek paneller: {panels}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1403"/>
        <source>Panel {index} ({name})</source>
        <translation>Panel {index} ({name})</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1409"/>
        <source>{panel}: 0° / ±45° / 90° ratio cannot be calculated because total ply count is 0.</source>
        <translation>{panel}: 0° / ±45° / 90° oranı hesaplanamıyor çünkü toplam kat sayısı 0.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1414"/>
        <source>{panel}: 0° / ±45° / 90° ratio is outside the allowed range. Total ply={total}.</source>
        <translation>{panel}: 0° / ±45° / 90° oranı izin verilen aralığın dışında. Toplam kat={total}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1425"/>
        <source>below minimum {value}%</source>
        <translation>minimum {value}%&apos;nin altında</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1427"/>
        <source>above maximum {value}%</source>
        <translation>maksimumun üzerinde {value}%</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1429"/>
        <source>OK</source>
        <translation>Uygun</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1431"/>
        <source>{group}: {count} ply ({pct}%) -&gt; {status}</source>
        <translation>{group}: {count} kat (%{pct}) -&gt; {status}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1440"/>
        <source>Allowed range per group: {min}% to {max}%.</source>
        <translation>Grup başına izin verilen aralık: %{min} ila %{max}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1456"/>
        <source>{group}={pct}%</source>
        <translation>{group}={pct}%</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1464"/>
        <source>Panel {index} ({name}): groups below the recommended {threshold}% minimum for the 0° / ±45° / 90° ratio: {details}.</source>
        <translation>Panel {index} ({name}): 0° / ±45° / 90° oranı için önerilen minimum {threshold}%&apos;nin altındaki gruplar: {details}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1635"/>
        <source>Panel {index} has zero thickness</source>
        <translation>Panel {index} sıfır kalınlığa sahiptir</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="1655"/>
        <source>Panel order invalid: P{left} (T={left_t}) is thinner than P{right} (T={right_t})</source>
        <translation>Panel sırası geçersiz: P{left} (T={left_t}), P{right}&apos;den (T={right_t}) daha incedir</translation>
    </message>
</context>
<context>
    <name>ConfigurePanelsDialog</name>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="112"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="793"/>
        <source>Configure Panels</source>
        <translation>Panelleri Yapılandır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="119"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="796"/>
        <source>Configure the ply counts for each panel. The sum of all counts determines the panel thickness. Panels must be ordered from thickest to thinnest.</source>
        <translation>Her panel için kat sayısını yapılandırın. Tüm sayıların toplamı panel kalınlığını belirler. Paneller kalından inceye doğru sıralanmalıdır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="130"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="802"/>
        <source>Panel</source>
        <translation>Panel</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="131"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="803"/>
        <source>0°</source>
        <translation>0°</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="132"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="804"/>
        <source>+45°</source>
        <translation>+45°</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="133"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="805"/>
        <source>-45°</source>
        <translation>-45°</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="134"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="806"/>
        <source>90°</source>
        <translation>90°</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="135"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="298"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="328"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="807"/>
        <source>Total</source>
        <translation>Toplam</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="136"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="808"/>
        <source>Ratio % (0/±45/90)</source>
        <translation>Oran % (0/±45/90)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="157"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="811"/>
        <source>Highlight problematic cells</source>
        <translation>Sorunlu hücreleri vurgula</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="286"/>
        <source>Panel {idx} has zero thickness</source>
        <translation>Panel {idx} sıfır kalınlığa sahiptir</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="292"/>
        <source>Panel {index} ({name}) has total ply count 0. Affected fields: panel name, total, and ratio.</source>
        <translation>Panel {index} ({name})&apos;nin toplam kat sayısı 0&apos;dır. Etkilenen alanlar: panel adı, toplam ve oran.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="309"/>
        <source>Panel {left} ({t_left}) is thinner than panel {right} ({t_right})</source>
        <translation>Panel {left} ({t_left}), panel {right} ({t_right})&apos;den daha incedir</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="322"/>
        <source>Panel order issue: Panel {left} is thinner than Panel {right}. Affected rows: both panels.</source>
        <translation>Panel sıralama sorunu: Panel {left}, Panel {right}&apos;den daha incedir. Etkilenen satırlar: her iki panel.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="338"/>
        <source>Panel {idx}: +45 and -45 counts are not balanced (+45={plus}, -45={minus}).</source>
        <translation>Panel {idx}: +45 ve -45 sayıları dengeli değil (+45={plus}, -45={minus}).</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="352"/>
        <source>Panel {index} ({name}): +45 and -45 counts are not balanced. Affected fields: +45 and -45.</source>
        <translation>Panel {index} ({name}): +45 ve -45 sayıları dengeli değil. Etkilenen alanlar: +45 ve -45.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="388"/>
        <source>Panel {index} ({name}): {group} ratio is {pct}%, which is {state}. Affected fields: matching orientation cells and ratio.</source>
        <translation>Panel {index} ({name}): {group} oranı %{pct} ve {state}. Etkilenen alanlar: ilgili yönelim hücreleri ve oran alanı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="395"/>
        <source>below the allowed minimum</source>
        <translation>izin verilen minimumun altında</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="397"/>
        <source>above the allowed maximum</source>
        <translation>izin verilen maksimumun üstünde</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="411"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="757"/>
        <source>Panel {index} ({name}): groups below the recommended {threshold}% minimum for the 0° / ±45° / 90° ratio: {details}.</source>
        <translation>Panel {index} ({name}): 0° / ±45° / 90° oranı için önerilen minimum {threshold}%&apos;nin altındaki gruplar: {details}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="416"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="749"/>
        <source>{group}={pct}%</source>
        <translation>{group}={pct}%</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="429"/>
        <source>Panel {index} ({name}): {group} ratio fell below the recommended {threshold}% minimum ({pct}%). Affected fields: matching orientation cells and ratio.</source>
        <translation>Panel {index} ({name}): {group} oranı önerilen minimum %{threshold} sınırının altına düştü (%{pct}). Etkilenen alanlar: ilgili yönelim hücreleri ve oran alanı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="460"/>
        <source>✗ Errors:</source>
        <translation>✗ Hatalar:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="463"/>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="471"/>
        <source>⚠ {count} warning(s) available (expand below).</source>
        <translation>⚠ {count} uyarı var (aşağıdan genişletebilirsiniz).</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="477"/>
        <source>✓ Panel configuration is valid</source>
        <translation>✓ Panel yapılandırması geçerli</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="493"/>
        <source>Warnings</source>
        <translation>Uyarılar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="496"/>
        <source>Warnings ({count})</source>
        <translation>Uyarılar ({count})</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="696"/>
        <source>Panel {index} ({name})</source>
        <translation>Panel {index} ({name})</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="702"/>
        <source>{panel}: 0° / ±45° / 90° ratio cannot be calculated because total ply count is 0.</source>
        <translation>{panel}: 0° / ±45° / 90° oranı hesaplanamıyor çünkü toplam kat sayısı 0.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="707"/>
        <source>{panel}: 0° / ±45° / 90° ratio is outside the allowed range. Total ply={total}.</source>
        <translation>{panel}: 0° / ±45° / 90° oranı izin verilen aralığın dışında. Toplam kat={total}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="718"/>
        <source>below minimum {value}%</source>
        <translation>minimum {value}%&apos;nin altında</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="720"/>
        <source>above maximum {value}%</source>
        <translation>maksimumun üzerinde {value}%</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="722"/>
        <source>OK</source>
        <translation>TAMAM</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="724"/>
        <source>{group}: {count} ply ({pct}%) -&gt; {status}</source>
        <translation>{group}: {count} kat (%{pct}) -&gt; {status}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="733"/>
        <source>Allowed range per group: {min}% to {max}%.</source>
        <translation>Grup başına izin verilen aralık: %{min} ila %{max}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="771"/>
        <source>Validation Warning</source>
        <translation>Doğrulama Uyarısı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="772"/>
        <source>The panel configuration has issues:

</source>
        <translation>Panel yapılandırmasında şu sorunlar var:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/basic_mode_panel.py" line="773"/>
        <source>

Do you want to save anyway?</source>
        <translation>Yine de kaydetmek istiyor musunuz?</translation>
    </message>
</context>
<context>
    <name>ContextHelpDialog</name>
    <message>
        <location filename="../sst/ui/widgets/help_hint.py" line="228"/>
        <location filename="../sst/ui/widgets/help_hint.py" line="236"/>
        <source>Details</source>
        <translation>Detaylar</translation>
    </message>
</context>
<context>
    <name>MainWindow</name>
    <message>
        <location filename="../sst/ui/main_window.py" line="437"/>
        <location filename="../sst/ui/main_window.py" line="2311"/>
        <source>SST Composite Optimizer - Turkish Aerospace Industries - TUSAŞ</source>
        <translation>SST Composite Optimizer - Turkish Aerospace Industries - TUSAŞ</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="476"/>
        <location filename="../sst/ui/main_window.py" line="2324"/>
        <source>Rule Profile:</source>
        <translation>Kural Profili:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="485"/>
        <location filename="../sst/ui/main_window.py" line="527"/>
        <location filename="../sst/ui/main_window.py" line="2325"/>
        <location filename="../sst/ui/main_window.py" line="2328"/>
        <source>New</source>
        <translation>Yeni</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="491"/>
        <location filename="../sst/ui/main_window.py" line="533"/>
        <location filename="../sst/ui/main_window.py" line="2326"/>
        <location filename="../sst/ui/main_window.py" line="2329"/>
        <source>Save</source>
        <translation>Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="518"/>
        <location filename="../sst/ui/main_window.py" line="2327"/>
        <source>Input Profile:</source>
        <translation>Giriş Profili:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="614"/>
        <location filename="../sst/ui/main_window.py" line="2320"/>
        <source>Settings</source>
        <translation>Ayarlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="625"/>
        <location filename="../sst/ui/main_window.py" line="2312"/>
        <source>SST Composite Optimizer</source>
        <translation>SST Composite Optimizer</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="670"/>
        <source>START</source>
        <translation>BAŞLAT</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="675"/>
        <source>Stop</source>
        <translation>Durdur</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="680"/>
        <source>Next</source>
        <translation>Sonraki</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="687"/>
        <location filename="../sst/ui/main_window.py" line="829"/>
        <location filename="../sst/ui/main_window.py" line="2313"/>
        <location filename="../sst/ui/main_window.py" line="2322"/>
        <source>Developer Mode</source>
        <translation>Geliştirici Modu</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="697"/>
        <location filename="../sst/ui/main_window.py" line="1765"/>
        <source>Status</source>
        <translation>Durum</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="700"/>
        <location filename="../sst/ui/main_window.py" line="1766"/>
        <source>Elapsed</source>
        <translation>Geçen Süre</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="703"/>
        <location filename="../sst/ui/main_window.py" line="1767"/>
        <source>Solutions</source>
        <translation>Çözümler</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="706"/>
        <location filename="../sst/ui/main_window.py" line="1768"/>
        <source>Unique</source>
        <translation>Benzersiz</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="709"/>
        <source>Best Score</source>
        <translation>En İyi Skor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="712"/>
        <source>All Runs</source>
        <translation>Tüm Çalıştırmalar</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="715"/>
        <location filename="../sst/ui/main_window.py" line="1771"/>
        <source>Phase</source>
        <translation>Faz</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="743"/>
        <location filename="../sst/ui/main_window.py" line="2314"/>
        <source>Log / Messages</source>
        <translation>Günlük / Mesajlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="810"/>
        <location filename="../sst/ui/main_window.py" line="2316"/>
        <source>&amp;File</source>
        <translation>&amp;Dosya</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="812"/>
        <location filename="../sst/ui/main_window.py" line="2317"/>
        <source>&amp;Export Results...</source>
        <translation>&amp;Sonuçları Dışa Aktar...</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="818"/>
        <location filename="../sst/ui/main_window.py" line="2318"/>
        <source>E&amp;xit</source>
        <translation>&amp;Çıkış</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="823"/>
        <location filename="../sst/ui/main_window.py" line="2319"/>
        <source>&amp;Settings</source>
        <translation>&amp;Ayarlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="824"/>
        <location filename="../sst/ui/main_window.py" line="2321"/>
        <source>Open Settings...</source>
        <translation>Ayarları Aç...</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="835"/>
        <location filename="../sst/ui/main_window.py" line="2323"/>
        <source>Show Console</source>
        <translation>Konsolu Göster</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="847"/>
        <location filename="../sst/ui/main_window.py" line="2331"/>
        <source>Theme</source>
        <translation>Tema</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="860"/>
        <location filename="../sst/ui/main_window.py" line="2332"/>
        <source>&amp;Language</source>
        <translation>&amp;Dil</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="874"/>
        <location filename="../sst/ui/main_window.py" line="2333"/>
        <source>&amp;Help</source>
        <translation>&amp;Yardım</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="876"/>
        <location filename="../sst/ui/main_window.py" line="2334"/>
        <source>&amp;About</source>
        <translation>&amp;Hakkında</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1023"/>
        <source>Select profile...</source>
        <translation>Profil seç...</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1062"/>
        <location filename="../sst/ui/main_window.py" line="1071"/>
        <source>No profile selected</source>
        <translation>Profil seçilmedi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1065"/>
        <location filename="../sst/ui/main_window.py" line="1074"/>
        <source>Unsaved changes</source>
        <translation>Kaydedilmemiş değişiklikler</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1067"/>
        <location filename="../sst/ui/main_window.py" line="1076"/>
        <source>Saved</source>
        <translation>Kaydedildi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1098"/>
        <source>Profile Save Error</source>
        <translation>Profil Kaydetme Hatası</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1099"/>
        <source>Failed to persist profiles: {error}</source>
        <translation>Profiller sürdürülemedi: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1108"/>
        <source>Save Rule Profile</source>
        <translation>Kural Profilini Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1109"/>
        <location filename="../sst/ui/main_window.py" line="1135"/>
        <source>Select or create a profile first.</source>
        <translation>Önce bir profil seçin veya oluşturun.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1126"/>
        <source>Rule profile saved</source>
        <translation>Kural profili kaydedildi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1134"/>
        <source>Save Input Profile</source>
        <translation>Giriş Profilini Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1152"/>
        <source>Input profile saved</source>
        <translation>Giriş profili kaydedildi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1160"/>
        <source>Unsaved Rule Profile Changes</source>
        <translation>Kaydedilmemiş Kural Profili Değişiklikleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1161"/>
        <source>Save changes to rule profile &apos;{name}&apos; before switching?</source>
        <translation>Geçiş yapmadan önce &apos;{name}&apos; kural profilindeki değişiklikler kaydedilsin mi?</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1180"/>
        <source>Unsaved Input Profile Changes</source>
        <translation>Kaydedilmemiş Giriş Profili Değişiklikleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1181"/>
        <source>Save changes to input profile &apos;{name}&apos; before switching?</source>
        <translation>Geçiş yapmadan önce &apos;{name}&apos; giriş profilindeki değişiklikler kaydedilsin mi?</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1254"/>
        <location filename="../sst/ui/main_window.py" line="1256"/>
        <location filename="../sst/ui/main_window.py" line="1264"/>
        <location filename="../sst/ui/main_window.py" line="1272"/>
        <source>New Rule Profile</source>
        <translation>Yeni Kural Profili</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1255"/>
        <source>Rule profile name:</source>
        <translation>Kural profili adı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1265"/>
        <location filename="../sst/ui/main_window.py" line="1314"/>
        <source>Profile name cannot be empty.</source>
        <translation>Profil adı boş olamaz.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1273"/>
        <location filename="../sst/ui/main_window.py" line="1322"/>
        <source>A profile named &apos;{name}&apos; already exists.</source>
        <translation>&apos;{name}&apos; adlı bir profil zaten mevcut.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1291"/>
        <source>Rule profile &apos;{name}&apos; created. Adjust settings and click Save.</source>
        <translation>&apos;{name}&apos; kural profili oluşturuldu. Ayarları yapın ve Kaydet&apos;e tıklayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1303"/>
        <location filename="../sst/ui/main_window.py" line="1305"/>
        <location filename="../sst/ui/main_window.py" line="1313"/>
        <location filename="../sst/ui/main_window.py" line="1321"/>
        <source>New Input Profile</source>
        <translation>Yeni Giriş Profili</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1304"/>
        <source>Input profile name:</source>
        <translation>Giriş profili adı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1340"/>
        <source>Input profile &apos;{name}&apos; created. Adjust settings and click Save.</source>
        <translation>&apos;{name}&apos; giriş profili oluşturuldu. Ayarları yapın ve Kaydet&apos;e tıklayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1376"/>
        <source>Rule Profile Load Error</source>
        <translation>Kural Profili Yükleme Hatası</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1377"/>
        <location filename="../sst/ui/main_window.py" line="1407"/>
        <source>Failed to apply profile &apos;{name}&apos;.</source>
        <translation>&apos;{name}&apos; profili uygulanamadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1406"/>
        <source>Input Profile Load Error</source>
        <translation>Giriş Profili Yükleme Hatası</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1456"/>
        <source>Test</source>
        <translation>Test</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1458"/>
        <source>Live</source>
        <translation>Canlı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1460"/>
        <source>Live Diversified</source>
        <translation>Canlı Çeşitlendirilmiş</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1462"/>
        <source>Live Smart</source>
        <translation>Canlı Akıllı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1483"/>
        <source>Feasible</source>
        <translation>Uygulanabilir</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1485"/>
        <source>Optimal</source>
        <translation>Optimum</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1487"/>
        <location filename="../sst/ui/main_window.py" line="1540"/>
        <source>Infeasible</source>
        <translation>Uygulanamaz</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1489"/>
        <source>Unknown</source>
        <translation>Bilinmiyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1491"/>
        <location filename="../sst/ui/main_window.py" line="1507"/>
        <location filename="../sst/ui/main_window.py" line="1529"/>
        <source>Stopped</source>
        <translation>Durduruldu</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1493"/>
        <source>Cancelled</source>
        <translation>İptal edildi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1495"/>
        <location filename="../sst/ui/main_window.py" line="1538"/>
        <location filename="../sst/ui/main_window.py" line="2710"/>
        <location filename="../sst/ui/main_window.py" line="2851"/>
        <location filename="../sst/ui/main_window.py" line="2929"/>
        <source>Error</source>
        <translation>Hata</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1503"/>
        <source>Finding First</source>
        <translation>İlk Çözüm Aranıyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1505"/>
        <source>Improving Current</source>
        <translation>Geçerli Çözüm İyileştiriliyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1516"/>
        <location filename="../sst/ui/main_window.py" line="1586"/>
        <source>Ready</source>
        <translation>Hazır</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1519"/>
        <source>{mode} Run</source>
        <translation>{mode} Çalıştır</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1520"/>
        <source>Solving</source>
        <translation>Çözülüyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1523"/>
        <source>Waiting ({status})</source>
        <translation>Bekleniyor ({status})</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1524"/>
        <source>Waiting</source>
        <translation>Beklemede</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1526"/>
        <source>Stopping</source>
        <translation>Durduruluyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1531"/>
        <source>Completed ({status})</source>
        <translation>Tamamlandı ({status})</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1532"/>
        <source>Completed</source>
        <translation>Tamamlandı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1535"/>
        <source>Attention ({status})</source>
        <translation>Dikkat ({status})</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1536"/>
        <source>Attention</source>
        <translation>Dikkat</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1547"/>
        <source>RUNNING</source>
        <translation>ÇALIŞIYOR</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1549"/>
        <source>WAITING</source>
        <translation>BEKLEMEDE</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1551"/>
        <source>STOPPING</source>
        <translation>DURDURULUYOR</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1554"/>
        <source>STOPPED</source>
        <translation>DURDURULDU</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1555"/>
        <source>DONE</source>
        <translation>TAMAMLANDI</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1557"/>
        <source>CHECK</source>
        <translation>KONTROL</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1559"/>
        <source>ERROR</source>
        <translation>HATA</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1561"/>
        <source>INFEASIBLE</source>
        <translation>UYGULANAMAZ</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1562"/>
        <source>READY</source>
        <translation>HAZIR</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1570"/>
        <source>{mode} solve in progress</source>
        <translation>{mode} çözümü devam ediyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1571"/>
        <source>Solve in progress</source>
        <translation>Çözüm devam ediyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1573"/>
        <source>Live run is waiting</source>
        <translation>Canlı çalıştırma beklemede</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1575"/>
        <source>Stopping current solve</source>
        <translation>Geçerli çözüm durduruluyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1578"/>
        <source>Solve stopped</source>
        <translation>Çözüm durduruldu</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1579"/>
        <source>Solve completed</source>
        <translation>Çözüm tamamlandı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1581"/>
        <source>Solve finished with warnings</source>
        <translation>Çözüm uyarılarla tamamlandı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1583"/>
        <source>Solve failed</source>
        <translation>Çözülemedi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1585"/>
        <source>No feasible solution found</source>
        <translation>Uygulanabilir bir çözüm bulunamadı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1616"/>
        <source>Configure inputs, rules, and solve mode to start a new run.</source>
        <translation>Yeni bir çalıştırma başlatmak için girişleri, kuralları ve çözüm modunu ayarlayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1622"/>
        <source>Mode: {mode}</source>
        <translation>Mod: {mode}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1624"/>
        <source>Phase: {phase}</source>
        <translation>Aşama: {phase}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1625"/>
        <source>Solutions: {count}</source>
        <translation>Çözümler: {count}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1627"/>
        <source>Best: {score}</source>
        <translation>En İyisi: {score}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1630"/>
        <source>Total Time: {elapsed}</source>
        <translation>Toplam Süre: {elapsed}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1637"/>
        <source>Solver status: {status}</source>
        <translation>Çözücü durumu: {status}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1638"/>
        <source>Use Next to continue exploring or Stop to finish the live session.</source>
        <translation>Keşfe devam etmek için Sonraki&apos;yi, canlı oturumu bitirmek için Durdur&apos;u kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1642"/>
        <source>The worker is shutting down. Controls will unlock as soon as it exits.</source>
        <translation>Arka plan süreci kapanıyor. Süreç sonlanır sonlanmaz kontroller yeniden açılacak.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1649"/>
        <source>Stopped after collecting {count} solutions.</source>
        <translation>{count} çözüm toplandıktan sonra durduruldu.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1654"/>
        <source>The solve was stopped before a final result was collected.</source>
        <translation>Nihai sonuç toplanmadan önce çözüm durduruldu.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1656"/>
        <source>Best score so far: {score}.</source>
        <translation>Şu ana kadarki en iyi skor: {score}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1660"/>
        <source>Collected {count} solutions.</source>
        <translation>{count} çözüm toplandı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1662"/>
        <source>Best score: {score}.</source>
        <translation>En iyi skor: {score}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1664"/>
        <source>Solver status: {status}.</source>
        <translation>Çözücü durumu: {status}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1666"/>
        <source>The solve completed successfully.</source>
        <translation>Çözüm başarıyla tamamlandı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1671"/>
        <source>Solver status: {status}. Review the log for more detail.</source>
        <translation>Çözücü durumu: {status}. Daha fazla ayrıntı için günlüğü inceleyin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1674"/>
        <source>Review the log and exported artifacts for more detail.</source>
        <translation>Daha fazla ayrıntı için günlüğü ve dışa aktarılan çıktıları inceleyin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1677"/>
        <source>Check the log / Messages panel for details.</source>
        <translation>Ayrıntılar için günlük / Mesajlar panelini kontrol edin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1680"/>
        <source>Relax rules or counts to continue.</source>
        <translation>Devam etmek için kuralları veya sayımları gevşetin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1769"/>
        <source>Run Best</source>
        <translation>Çalıştırma En İyisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1770"/>
        <source>Session Best</source>
        <translation>Oturum En İyisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1776"/>
        <source>Not Started</source>
        <translation>Başlatılmadı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1777"/>
        <source>Idle</source>
        <translation>Boşta</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1779"/>
        <source>00:00.00</source>
        <translation>00:00.00</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1786"/>
        <source>{score} (Run {run_id})</source>
        <translation>{score} (Çalıştırma {run_id})</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1792"/>
        <source>Mode: {value}</source>
        <translation>Mod: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1794"/>
        <source>Session Best: {value} | Unique: {count}</source>
        <translation>Oturum En İyisi: {value} | Benzersiz: {count}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1799"/>
        <source>Phase: {value}</source>
        <translation>Aşama: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1801"/>
        <source>Total Time: {value}</source>
        <translation>Toplam Süre: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="1863"/>
        <source>Run {run_id}: {score}</source>
        <translation>Çalıştırma {run_id}: {score}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2109"/>
        <source>Light</source>
        <translation>Aydınlık</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2111"/>
        <source>Graphite</source>
        <translation>Grafit</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2113"/>
        <source>Night</source>
        <translation>Gece</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2115"/>
        <source>Obsidian</source>
        <translation>Obsidyen</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2117"/>
        <source>Ember</source>
        <translation>Kor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2130"/>
        <source>Rule Weight Max ({value})...</source>
        <translation>Kural Ağırlık Üst Sınırı ({value})...</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2229"/>
        <source>Rule Weight Limit</source>
        <translation>Kural Ağırlık Sınırı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2230"/>
        <source>Maximum rule weight:</source>
        <translation>Maksimum kural ağırlığı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2268"/>
        <source>System</source>
        <translation>Sistem</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2270"/>
        <source>English</source>
        <translation>İngilizce</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2272"/>
        <source>Türkçe</source>
        <translation>Türkçe</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2289"/>
        <source>Language Change</source>
        <translation>Dil Değişikliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2290"/>
        <source>Stop the active solve before switching language.</source>
        <translation>Dil değiştirmeden önce aktif çözümü durdurun.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2540"/>
        <source>Live run is waiting for Next or Stop</source>
        <translation>Canlı çalıştırma Sonraki veya Durdur komutunu bekliyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2571"/>
        <location filename="../sst/ui/main_window.py" line="3132"/>
        <source>First solution received</source>
        <translation>İlk çözüm alındı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2599"/>
        <source>Live run is restarting with a new seed</source>
        <translation>Canlı çalıştırma yeni bir tohumla yeniden başlıyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2699"/>
        <source>Validation Error</source>
        <translation>Doğrulama Hatası</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2700"/>
        <source>Please fix the following issues:

</source>
        <translation>Lütfen şu sorunları düzeltin:</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2711"/>
        <source>Failed to prepare solve request.

{message}</source>
        <translation>Çözüm isteği hazırlanamadı.

{message}</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2732"/>
        <source>Preparing the solve request and launching the worker.</source>
        <translation>Çözüm isteği hazırlanıyor ve arka plan süreci başlatılıyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="2851"/>
        <location filename="../sst/ui/main_window.py" line="2929"/>
        <source>Failed to start worker process</source>
        <translation>Arka plan süreci başlatılamadı</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3110"/>
        <source>Solve Error</source>
        <translation>Çözüm Hatası</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3337"/>
        <source>Export Failed</source>
        <translation>Dışa Aktarma Başarısız</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3338"/>
        <source>Unable to open artifacts folder.</source>
        <translation>Çıktı klasörü açılamadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3346"/>
        <source>About SST Composite Optimizer</source>
        <translation>SST Composite Optimizer Hakkında</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3348"/>
        <source>&lt;h3&gt;SST Composite Optimizer&lt;/h3&gt;&lt;p&gt;Version 1.0.0&lt;/p&gt;&lt;p&gt;A production-ready desktop application for composite laminate optimization.&lt;/p&gt;&lt;p&gt;&lt;b&gt;Turkish Aerospace Industries - TUSAŞ&lt;/b&gt;&lt;/p&gt;&lt;p&gt;This software uses advanced constraint programming to find optimal stacking sequences for composite laminates while satisfying manufacturing and design rules.&lt;/p&gt;</source>
        <translation>&lt;h3&gt;SST Composite Optimizer&lt;/h3&gt;&lt;p&gt;Sürüm 1.0.0&lt;/p&gt;&lt;p&gt;Kompozit laminat optimizasyonu için üretime hazır bir masaüstü uygulamasıdır.&lt;/p&gt;&lt;p&gt;&lt;b&gt;Turkish Aerospace Industries - TUSAŞ&lt;/b&gt;&lt;/p&gt;&lt;p&gt;Bu yazılım, üretim ve tasarım kurallarını sağlarken kompozit laminatlar için en uygun dizilimleri bulmak amacıyla gelişmiş kısıt programlama yöntemleri kullanır.&lt;/p&gt;</translation>
    </message>
    <message>
        <source>Info</source>
        <translation>Bilgi</translation>
    </message>
    <message>
        <source>Application information</source>
        <translation>Uygulama bilgileri</translation>
    </message>
    <message>
        <source>Desktop application for composite laminate optimization.</source>
        <translation>Kompozit laminat optimizasyonu için masaüstü uygulaması.</translation>
    </message>
    <message>
        <source>Version</source>
        <translation>Sürüm</translation>
    </message>
    <message>
        <source>Update channel</source>
        <translation>Güncelleme kanalı</translation>
    </message>
    <message>
        <source>Downloads</source>
        <translation>İndirmeler</translation>
    </message>
    <message>
        <source>Update manifest</source>
        <translation>Güncelleme manifesti</translation>
    </message>
    <message>
        <source>Credits</source>
        <translation>Katkılar</translation>
    </message>
    <message>
        <source>Application developer</source>
        <translation>Uygulama geliştirici</translation>
    </message>
    <message>
        <source>Testing and documentation</source>
        <translation>Test ve dökümantasyon</translation>
    </message>
    <message>
        <source>Update checks read the public release manifest and open the download page when a newer desktop build is available.</source>
        <translation>Güncelleme kontrolleri public yayın manifestini okur ve daha yeni bir masaüstü build'i mevcut olduğunda indirme sayfasını açar.</translation>
    </message>
    <message>
        <source>Close</source>
        <translation>Kapat</translation>
    </message>
    <message>
        <source>Check for Updates...</source>
        <translation>Güncellemeleri Kontrol Et...</translation>
    </message>
    <message>
        <source>Update Check</source>
        <translation>Güncelleme Kontrolü</translation>
    </message>
    <message>
        <source>An update check is already running.</source>
        <translation>Güncelleme kontrolü zaten çalışıyor.</translation>
    </message>
    <message>
        <source>Update Check Failed</source>
        <translation>Güncelleme Kontrolü Başarısız</translation>
    </message>
    <message>
        <source>Unable to read the update check result.</source>
        <translation>Güncelleme kontrolü sonucu okunamadı.</translation>
    </message>
    <message>
        <source>Unable to check for updates.

{error}</source>
        <translation>Güncellemeler kontrol edilemedi.

{error}</translation>
    </message>
    <message>
        <source>Update Channel Not Available</source>
        <translation>Güncelleme Kanalı Kullanılamıyor</translation>
    </message>
    <message>
        <source>No update channel has been published for {platform} yet.</source>
        <translation>{platform} için henüz güncelleme kanalı yayınlanmadı.</translation>
    </message>
    <message>
        <source>You can open the public downloads page to see available versions.</source>
        <translation>Mevcut sürümleri görmek için public indirme sayfasını açabilirsiniz.</translation>
    </message>
    <message>
        <source>No Updates Available</source>
        <translation>Güncelleme Yok</translation>
    </message>
    <message>
        <source>You are already running the latest version ({version}).</source>
        <translation>Zaten en güncel sürümü kullanıyorsunuz ({version}).</translation>
    </message>
    <message>
        <source>Update Available</source>
        <translation>Güncelleme Var</translation>
    </message>
    <message>
        <source>A new version of SST Composite Optimizer is available.</source>
        <translation>SST Composite Optimizer için yeni bir sürüm mevcut.</translation>
    </message>
    <message>
        <source>Current version: {version}</source>
        <translation>Mevcut sürüm: {version}</translation>
    </message>
    <message>
        <source>Latest version: {version}</source>
        <translation>Son sürüm: {version}</translation>
    </message>
    <message>
        <source>Download Latest</source>
        <translation>Son Sürümü İndir</translation>
    </message>
    <message>
        <source>All Versions</source>
        <translation>Tüm Sürümler</translation>
    </message>
    <message>
        <source>Later</source>
        <translation>Daha Sonra</translation>
    </message>
    <message>
        <source>Open Link Failed</source>
        <translation>Bağlantı Açılamadı</translation>
    </message>
    <message>
        <source>Unable to open the update link.</source>
        <translation>Güncelleme bağlantısı açılamadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3382"/>
        <source>Infeasible Result</source>
        <translation>Uygulanamaz Sonuç</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3385"/>
        <source>The current model is infeasible.

Do you want to relax rules or relax counts?</source>
        <translation>Mevcut model uygulanamaz durumda.

Kuralları mı gevşetmek istiyorsunuz, yoksa sayımları mı gevşetmek istiyorsunuz?</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3391"/>
        <source>Rule relaxation runs the existing infeasibility analysis. Count relaxation starts Layout Advisor and streams feasible count suggestions.</source>
        <translation>Kural gevşetme mevcut uygulanamazlık analizini çalıştırır. Sayım gevşetme ise Yerleşim Danışmanı&apos;nı başlatır ve uygulanabilir kat sayısı önerilerini akıtır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3395"/>
        <source>Relax Rules</source>
        <translation>Kuralları Gevşet</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3396"/>
        <source>Relax Counts</source>
        <translation>Sayıları Gevşet</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3469"/>
        <source>Confirm Exit</source>
        <translation>Çıkışı Onayla</translation>
    </message>
    <message>
        <location filename="../sst/ui/main_window.py" line="3470"/>
        <source>A solve is currently running. Are you sure you want to exit?</source>
        <translation>Şu anda bir çözüm çalışıyor. Çıkmak istediğinize emin misiniz?</translation>
    </message>
</context>
<context>
    <name>MaterialSetupDialog</name>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="46"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="548"/>
        <source>Material Setup</source>
        <translation>Malzeme Ayarları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="56"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="551"/>
        <source>Define the global lamina card and optional panel/ply overrides used for post-process ABD calculation.</source>
        <translation>ABD son işlemi için kullanılacak genel lamina kartını ve isteğe bağlı panel/kat geçersiz kılmalarını tanımlayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="63"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="554"/>
        <source>Units</source>
        <translation>Birimler</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="68"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="555"/>
        <source>Modulus:</source>
        <translation>Modül:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="74"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="556"/>
        <source>Length:</source>
        <translation>Uzunluk:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="78"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="557"/>
        <source>Global Card:</source>
        <translation>Genel Kart:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="84"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="558"/>
        <source>Material Cards</source>
        <translation>Malzeme Kartları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="87"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="559"/>
        <source>Add Card</source>
        <translation>Kart Ekle</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="88"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="560"/>
        <source>Remove Card</source>
        <translation>Kartı Kaldır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="105"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="561"/>
        <source>Panel Overrides</source>
        <translation>Panel Geçersiz Kılmaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="108"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="562"/>
        <source>Add Panel Override</source>
        <translation>Panel Geçersiz Kılma Ekle</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="109"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="563"/>
        <source>Remove Panel Override</source>
        <translation>Panel Geçersiz Kılmayı Kaldır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="126"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="564"/>
        <source>Ply Overrides</source>
        <translation>Kat Geçersiz Kılmaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="129"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="565"/>
        <source>Add Ply Override</source>
        <translation>Kat Geçersiz Kılma Ekle</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="130"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="566"/>
        <source>Remove Ply Override</source>
        <translation>Kat Geçersiz Kılmayı Kaldır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="276"/>
        <source>ABD calculation disabled until materials are valid:
- </source>
        <translation>Malzemeler geçerli olana kadar ABD hesabı devre dışı bırakıldı:
- </translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="283"/>
        <source>Warnings:
- </source>
        <translation>Uyarılar:
- </translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="287"/>
        <source>Materials are valid for ABD calculation.</source>
        <translation>Malzemeler ABD hesabı için geçerlidir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="580"/>
        <source>ID</source>
        <translation>İD</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="581"/>
        <source>Name</source>
        <translation>İsim</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="582"/>
        <source>E1</source>
        <translation>E1</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="583"/>
        <source>E2</source>
        <translation>E2</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="584"/>
        <source>G12</source>
        <translation>G12</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="585"/>
        <source>nu12</source>
        <translation>nu12</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="586"/>
        <source>Ply Thickness</source>
        <translation>Kat Kalınlığı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="592"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="597"/>
        <source>Panel</source>
        <translation>Panel</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="592"/>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="597"/>
        <source>Card ID</source>
        <translation>Kart Kimliği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/material_setup_dialog.py" line="597"/>
        <source>Ply #</source>
        <translation>Kat #</translation>
    </message>
</context>
<context>
    <name>PaintGridDialog</name>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="93"/>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="262"/>
        <source>Configure Paint Grid</source>
        <translation>Boya Izgarasını Yapılandır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="100"/>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="266"/>
        <source>Select a tool, then click a cell. Angle tools paint to the left in the same row. DROP paints to the right. NULL erases explicit paint.</source>
        <translation>Bir araç seçin, ardından bir hücreye tıklayın. Açı araçları aynı satırda sola doğru boyar. DROP sağa doğru boyar. NULL ise elle yapılan boyamayı siler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="108"/>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="271"/>
        <source>Tools</source>
        <translation>Araçlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="119"/>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="273"/>
        <source>Clear All</source>
        <translation>Tümünü Temizle</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="142"/>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="275"/>
        <source>Paint Details</source>
        <translation>Boya Detayları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="179"/>
        <source>Ready.</source>
        <translation>Hazır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="247"/>
        <source>Paint updated.</source>
        <translation>Boya güncellendi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="352"/>
        <source>{name}: 0 {u0}/{t0}, 90 {u90}/{t90}, +45 {u45}/{t45}, -45 {um45}/{tm45}, DROP {drop}</source>
        <translation>{name}: 0 {u0}/{t0}, 90 {u90}/{t90}, +45 {u45}/{t45}, -45 {um45}/{tm45}, DÜŞÜK {drop}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/paint_grid_dialog.py" line="366"/>
        <source>Locked cells: {count}</source>
        <translation>Kilitli hücreler: {count}</translation>
    </message>
</context>
<context>
    <name>ResultsPanel</name>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="227"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3355"/>
        <source>Run:</source>
        <translation>Çalıştırma:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="229"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3356"/>
        <source>Go to Live</source>
        <translation>Canlı Yayına Git</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="237"/>
        <source>Viewing history — live updates continue in background</source>
        <translation>Geçmiş görüntüleniyor; canlı güncellemeler arka planda sürüyor</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="255"/>
        <location filename="../sst/ui/panels/results_panel.py" line="450"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3359"/>
        <source>All (session)</source>
        <translation>Hepsi (oturum)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="256"/>
        <location filename="../sst/ui/panels/results_panel.py" line="451"/>
        <location filename="../sst/ui/panels/results_panel.py" line="495"/>
        <location filename="../sst/ui/panels/results_panel.py" line="497"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3362"/>
        <source>Live (current run)</source>
        <translation>Canlı (geçerli çalıştırma)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="263"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2068"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3381"/>
        <source>Rank</source>
        <translation>Sıra</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="264"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3382"/>
        <source>Run</source>
        <translation>Çalıştırma</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="266"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2115"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3383"/>
        <source>Penalty</source>
        <translation>Penaltı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="265"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2078"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2146"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3384"/>
        <source>Found (s)</source>
        <translation>Bulundu (sn)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="267"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2074"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2143"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3385"/>
        <source>Solution ID</source>
        <translation>Çözüm ID</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="268"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2081"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3386"/>
        <source>Signature</source>
        <translation>İmza</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="285"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3354"/>
        <source>Top-N Live Leaderboard</source>
        <translation>Canlı Top-N Sıralaması</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="313"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3389"/>
        <source>Preview</source>
        <translation>Önizleme</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="319"/>
        <source>Zoom:</source>
        <translation>Yakınlaştır:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="333"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3391"/>
        <source>Fit</source>
        <translation>Sığdır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="343"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3395"/>
        <source>Calculate ABD</source>
        <translation>ABD&apos;yi hesapla</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="353"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3397"/>
        <source>Export JSON</source>
        <translation>JSON&apos;u dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="358"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3398"/>
        <source>Export PNG</source>
        <translation>PNG&apos;yi dışa aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="363"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3399"/>
        <source>Export Excel</source>
        <translation>Excel&apos;i Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="368"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2805"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3400"/>
        <source>Export Detailed PDF</source>
        <translation>Ayrıntılı PDF&apos;i Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="373"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3401"/>
        <source>Open Folder</source>
        <translation>Klasörü Aç</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="378"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3402"/>
        <source>Save Run…</source>
        <translation>Çalıştırmayı Kaydet…</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="383"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3403"/>
        <source>Save Session…</source>
        <translation>Oturumu Kaydet…</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="400"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1052"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2269"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3393"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3416"/>
        <source>No solution to display</source>
        <translation>Görüntülenecek çözüm yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="465"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1061"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2480"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2485"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3426"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3427"/>
        <source>Select a solution first.</source>
        <translation>Önce bir çözüm seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="568"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3376"/>
        <source>Seed {seed} (Run {run_id})</source>
        <translation>Tohum {seed} (Çalıştırma {run_id})</translation>
    </message>
    <message>
        <source>Showing all unique session results — live updates are included automatically</source>
        <translation type="vanished">Oturumdaki tüm benzersiz sonuçlar gösteriliyor; canlı güncellemeler otomatik olarak eklenir</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="783"/>
        <source>Viewing Run {run_id} history — live updates continue in background</source>
        <translation>Çalıştırma {run_id} geçmişi gösteriliyor; canlı güncellemeler arka planda sürüyor</translation>
    </message>
    <message>
        <source>Session: {solutions} unique solutions across {runs} runs.</source>
        <translation type="vanished">Oturum: {runs} çalıştırmada {solutions} benzersiz çözüm.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="808"/>
        <location filename="../sst/ui/panels/results_panel.py" line="833"/>
        <source>Lower penalty is better.</source>
        <translation>Daha düşük ceza daha iyidir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="823"/>
        <source>Current run</source>
        <translation>Geçerli çalıştırma</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="825"/>
        <source>Run {run_id}</source>
        <translation>Çalıştırma {run_id}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="828"/>
        <source>{label}: {solutions} unique solutions.</source>
        <translation>{label}: {solutions} benzersiz çözümler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="848"/>
        <source>Diversified: {stats}</source>
        <translation>Çeşitlendirme: {stats}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1172"/>
        <source>Soft penalties: none</source>
        <translation>Yumuşak cezalar: yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1174"/>
        <source>Soft penalties (total {total}):</source>
        <translation>Yumuşak cezalar (toplam {total}):</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1180"/>
        <source>... and {count} more</source>
        <translation>... ve {count} tane daha</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1551"/>
        <source>Solution Report - Rank {rank}</source>
        <translation>Çözüm Raporu - Sıra {rank}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1612"/>
        <source>Solution Report</source>
        <translation>Çözüm Raporu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1617"/>
        <source>Summary:</source>
        <translation>Özet:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1664"/>
        <source>Soft Rule Penalties:</source>
        <translation>Yumuşak Kural Cezaları:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1672"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1727"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1740"/>
        <source>  none</source>
        <translation>  yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1676"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1811"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2402"/>
        <source>Rule Penalties:</source>
        <translation>Kural Cezaları:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1703"/>
        <source>{rule}: {penalty} points, {count} violations</source>
        <translation>{rule}: {penalty} puan, {count} ihlal</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1712"/>
        <source>{rule}: {penalty} points</source>
        <translation>{rule}: {penalty} puan</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1720"/>
        <source>{rule}: {count} violations</source>
        <translation>{rule}: {count} ihlalleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1734"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2326"/>
        <source>Metrics:</source>
        <translation>Metrikler:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1748"/>
        <source>Grid ({rows}x{cols}):</source>
        <translation>Izgara ({rows}x{cols}):</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1252"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1752"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1778"/>
        <source>No grid payload available for this solution.</source>
        <translation>Bu çözüm için ızgara verisi yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="348"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3396"/>
        <source>Edit Solution…</source>
        <translation>Çözümü Düzenle…</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="769"/>
        <source>Showing all unique session results and manual variants — live updates are included automatically</source>
        <translation>Oturumdaki tüm benzersiz sonuçlar ve manuel varyantlar gösteriliyor; canlı güncellemeler otomatik eklenir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="776"/>
        <source>Viewing manual variants — solver runs continue in background</source>
        <translation>Manuel varyantlar gösteriliyor; çözücü çalışmaları arka planda sürüyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="802"/>
        <source>Session: {solutions} unique solver solutions, {variants} manual variants across {runs} runs.</source>
        <translation>Oturum: {runs} koşuda {solutions} benzersiz çözücü sonucu ve {variants} manuel varyant.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="811"/>
        <source>Variants: {count} manual variants in this session.</source>
        <translation>Varyantlar: bu oturumda {count} manuel varyant var.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="815"/>
        <source>Manual variants are audit-driven and do not have a solver penalty.</source>
        <translation>Manuel varyantlar audit odaklıdır; çözücü cezası yoktur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="892"/>
        <location filename="../sst/ui/panels/results_panel.py" line="894"/>
        <source>Variants</source>
        <translation>Varyantlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="904"/>
        <source>Variant</source>
        <translation>Varyant</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="910"/>
        <source>N/A</source>
        <translation>Yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1194"/>
        <source>Manual variant from Run {run_id}, Solution {solution_id}</source>
        <translation>Koşu {run_id}, Çözüm {solution_id} tabanlı manuel varyant</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1199"/>
        <source>Manually edited solver solution. Original solver penalty: {penalty}</source>
        <translation>Elle düzenlenmiş çözücü sonucu. Orijinal çözücü cezası: {penalty}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1258"/>
        <source>Selected solution grid has inconsistent width at row {row}.</source>
        <translation>Seçilen çözüm ızgarasında {row}. satırın genişliği tutarsız.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1417"/>
        <location filename="../sst/ui/panels/results_panel.py" line="1462"/>
        <source>Edit Solution</source>
        <translation>Çözümü Düzenle</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1418"/>
        <source>Failed to prepare the solution editor: {error}</source>
        <translation>Çözüm düzenleyicisi hazırlanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1422"/>
        <source>Solution {solution_id}</source>
        <translation>Çözüm {solution_id}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1463"/>
        <source>The selected solution could not be updated.</source>
        <translation>Seçili çözüm güncellenemedi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1781"/>
        <source>Rank: {rank}</source>
        <translation>Sıra: {rank}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1783"/>
        <source>Solution ID: {solution_id}</source>
        <translation>Çözüm ID: {solution_id}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1788"/>
        <source>Soft penalty: {penalty}</source>
        <translation>Yumuşak ceza: {penalty}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1797"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2315"/>
        <source>Status: {status}</source>
        <translation>Durum: {status}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="1802"/>
        <source>Signature: {signature}…</source>
        <translation>İmza: {signature}…</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2023"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2033"/>
        <source>Row</source>
        <translation>Satır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2065"/>
        <source>Field</source>
        <translation>Alan</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2065"/>
        <source>Value</source>
        <translation>Değer</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2071"/>
        <source>Run ID</source>
        <translation>Çalıştırma ID</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2072"/>
        <source>Seed</source>
        <translation>Tohum</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2073"/>
        <source>Mode</source>
        <translation>Mod</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2075"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2144"/>
        <source>Status</source>
        <translation>Durum</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2076"/>
        <source>Soft penalty</source>
        <translation>Yumuşak ceza</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2082"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2147"/>
        <source>Rows</source>
        <translation>Satırlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2083"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2148"/>
        <source>Panels</source>
        <translation>Paneller</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2090"/>
        <source>Entry Type</source>
        <translation>Kayıt Türü</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2090"/>
        <source>Manual Variant</source>
        <translation>Manuel Varyant</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2090"/>
        <source>Edited Solver Solution</source>
        <translation>Düzenlenmiş Çözücü Sonucu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2091"/>
        <source>Source Run</source>
        <translation>Kaynak Koşu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2092"/>
        <source>Source Solution</source>
        <translation>Kaynak Çözüm</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2093"/>
        <source>Original Solver Penalty</source>
        <translation>Orijinal Çözücü Cezası</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2099"/>
        <source>Summary</source>
        <translation>Özet</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2105"/>
        <source>Grid</source>
        <translation>Izgara</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2114"/>
        <source>Rule</source>
        <translation>Kural</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2116"/>
        <source>Violations</source>
        <translation>İhlaller</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2123"/>
        <source>Rule Penalties</source>
        <translation>Kural Cezaları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2133"/>
        <source>No results available for Excel export.</source>
        <translation>Excel dışa aktarımı için sonuç yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2145"/>
        <source>Objective</source>
        <translation>Amaç Değeri</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2185"/>
        <source>Solution {index}</source>
        <translation>Çözüm {index}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2193"/>
        <source>Results</source>
        <translation>Sonuçlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2202"/>
        <source>Code</source>
        <translation>Kod</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2202"/>
        <source>Message</source>
        <translation>Mesaj</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2211"/>
        <source>Warnings</source>
        <translation>Uyarılar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2276"/>
        <source>Image not found</source>
        <translation>Resim bulunamadı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2282"/>
        <source>Failed to load image</source>
        <translation>Resim yüklenemedi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2314"/>
        <source>Solution #{index}</source>
        <translation>Çözüm #{index}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2317"/>
        <source>Objective: {objective}</source>
        <translation>Hedef: {objective}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2319"/>
        <source>Time: {seconds:.2f}s</source>
        <translation>Zaman: {seconds:.2f}s</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2320"/>
        <source>Seed: {seed}</source>
        <translation>Tohum: {seed}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2327"/>
        <source>  Symmetric: {value}</source>
        <translation>Simetrik: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2328"/>
        <source>  Balanced: {value}</source>
        <translation>Dengeli: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2330"/>
        <source>  Max Contiguity: {value}</source>
        <translation>Maksimum Bitişiklik: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2333"/>
        <source>  Drop Monotonic: {value}</source>
        <translation>Drop Monotonisi: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2340"/>
        <source>  Drop Strategy: {raw} -&gt; {norm}</source>
        <translation>Drop Stratejisi: {raw} -&gt; {norm}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2342"/>
        <source>  Drop Strategy: {norm}</source>
        <translation>Drop Stratejisi: {norm}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2344"/>
        <source>  Drop Adjacent Pairs: {value}</source>
        <translation>Bitişik Drop Çiftleri: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2349"/>
        <source>  Drop Max Consecutive: {value}</source>
        <translation>Maksimum Ardışık Drop: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2354"/>
        <source>  Drop Surface Count: {value}</source>
        <translation>Yüzey Drop Sayısı: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2363"/>
        <source>  Valleys: {value}</source>
        <translation>Vadiler: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2366"/>
        <source>  Valley depth total: {value}</source>
        <translation>Vadi derinliği toplamı: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2374"/>
        <source>  Angle valleys: {value}</source>
        <translation>Açılı vadiler: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2379"/>
        <source>  Angle valley depth total: {value}</source>
        <translation>Toplam açı vadi derinliği: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2386"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2395"/>
        <source>  Alternation conflicts: {value}</source>
        <translation>Alternasyon Çakışmaları: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2392"/>
        <source>  Same-angle order conflicts: {value}</source>
        <translation>Aynı Açı Sıra Çakışmaları: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2411"/>
        <source>Notes:</source>
        <translation>Notlar:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2418"/>
        <source>Warnings:</source>
        <translation>Uyarılar:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2442"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2902"/>
        <source>ABD calculation in progress.</source>
        <translation>ABD hesaplaması devam ediyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2446"/>
        <source>Compute ply-by-ply and panel ABD matrices.</source>
        <translation>Kat-kat ve panel ABD matrislerini hesaplayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2449"/>
        <source>ABD calculation unavailable.</source>
        <translation>ABD hesaplaması mevcut değil.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2483"/>
        <source>No solved result is available for ABD calculation.</source>
        <translation>ABD hesaplaması için çözülmüş sonuç mevcut değildir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2488"/>
        <source>Selected solution payload is invalid.</source>
        <translation>Seçilen çözüm verisi geçersiz.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2513"/>
        <source>No grid data available for ABD calculation.</source>
        <translation>ABD hesaplaması için ızgara verisi yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2517"/>
        <source>Selected solution grid has inconsistent width.</source>
        <translation>Seçilen çözüm ızgarası tutarsız genişliğe sahip.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2617"/>
        <source>Export Solution</source>
        <translation>Çözümü Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2619"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2646"/>
        <source>JSON Files (*.json)</source>
        <translation>JSON Dosyaları (*.json)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2628"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2655"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2681"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2707"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2846"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3035"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3098"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3224"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3262"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3293"/>
        <source>Export Successful</source>
        <translation>Dışa Aktarma Başarılı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2629"/>
        <source>Solution exported to {path}</source>
        <translation>Çözüm şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2634"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2661"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2687"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2713"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2786"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2796"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2861"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3235"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3268"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3299"/>
        <source>Export Failed</source>
        <translation>Dışa Aktarma Başarısız</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2635"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2662"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3269"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3300"/>
        <source>Failed to export: {error}</source>
        <translation>Dışa aktarılamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2644"/>
        <source>Export Results</source>
        <translation>Sonuçları Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2656"/>
        <source>Results exported to {path}</source>
        <translation>Sonuçlar şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2671"/>
        <source>Export Solution Workbook</source>
        <translation>Çözüm Çalışma Kitabını Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2673"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2699"/>
        <source>Excel Files (*.xlsx)</source>
        <translation>Excel Dosyaları (*.xlsx)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2682"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2708"/>
        <source>Excel exported to {path}</source>
        <translation>Excel şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2688"/>
        <location filename="../sst/ui/panels/results_panel.py" line="2714"/>
        <source>Failed to export Excel: {error}</source>
        <translation>Excel dışa aktarılamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2697"/>
        <source>Export Results Workbook</source>
        <translation>Sonuç Çalışma Kitabını Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2787"/>
        <source>Select a leaderboard solution first.</source>
        <translation>Önce bir skor tablosu çözümü seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2797"/>
        <source>Failed to prepare detailed report input: {error}</source>
        <translation>Ayrıntılı rapor girişi hazırlanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2807"/>
        <source>PDF Files (*.pdf)</source>
        <translation>PDF Dosyaları (*.pdf)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2847"/>
        <source>Detailed PDF exported to {path}</source>
        <translation>Ayrıntılı PDF şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2862"/>
        <source>Failed to export detailed PDF: {error}</source>
        <translation>Ayrıntılı PDF dışa aktarılamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2880"/>
        <source>ABD Calculation</source>
        <translation>ABD Hesaplaması</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2881"/>
        <source>Cannot prepare ABD input: {error}</source>
        <translation>ABD girdisi hazırlanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2920"/>
        <source>ABD Calculation Failed</source>
        <translation>ABD Hesaplaması Başarısız</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="2921"/>
        <source>Failed to compute ABD report: {error}</source>
        <translation>ABD raporu hesaplanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3011"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3044"/>
        <source>Save Run Export</source>
        <translation>Çalıştırma Dışa Aktarımını Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3036"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3099"/>
        <source>Run exported to {path}</source>
        <translation>Çalıştırma şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3106"/>
        <source>Save Session Export</source>
        <translation>Oturumu Dışa Aktarmayı Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3225"/>
        <source>Session exported to {path}</source>
        <translation>Oturum şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3235"/>
        <source>No grid data for this solution.</source>
        <translation>Bu çözüm için ızgara verisi yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3241"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3282"/>
        <source>Export Image</source>
        <translation>Görseli Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3243"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3284"/>
        <source>PNG Files (*.png)</source>
        <translation>PNG Dosyaları (*.png)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3263"/>
        <location filename="../sst/ui/panels/results_panel.py" line="3294"/>
        <source>Image exported to {path}</source>
        <translation>Görsel şu konuma aktarıldı: {path}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3332"/>
        <source>Error</source>
        <translation>Hata</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/results_panel.py" line="3333"/>
        <source>Failed to open folder: {error}</source>
        <translation>Klasör açılamadı: {error}</translation>
    </message>
</context>
<context>
    <name>RuleCardWidget</name>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1408"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1588"/>
        <source>Enabled</source>
        <translation>Etkinleştirilmiş</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1418"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1580"/>
        <source>Mode:</source>
        <translation>Mod:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1423"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1431"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1582"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1585"/>
        <source>Hard</source>
        <translation>Zor</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1424"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1436"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1583"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1585"/>
        <source>Soft</source>
        <translation>Yumuşak</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1445"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1590"/>
        <source>Weight:</source>
        <translation>Ağırlık:</translation>
    </message>
</context>
<context>
    <name>RuleLocalization</name>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="542"/>
        <source>Mid-Plane Symmetry</source>
        <translation>Orta-düzlem simetrisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="543"/>
        <source>Adjacent Angle Change</source>
        <translation>Komşu açı geçişi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="544"/>
        <source>Outer Ply Orientation</source>
        <translation>Dış katman yönelimi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="545"/>
        <source>Surface Drop Protection</source>
        <translation>Yüzey drop koruması</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="546"/>
        <source>Mid-Plane Drop Protection</source>
        <translation>Orta-düzlem drop koruması</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="547"/>
        <source>Same-Angle Run Limit</source>
        <translation>Aynı açı blok sınırı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="548"/>
        <source>Same-Angle Adjacency</source>
        <translation>Aynı açı komşuluğu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="549"/>
        <source>Interlaminar Shear</source>
        <translation>Katmanlar arası kayma</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="550"/>
        <source>+45/-45 Pairing</source>
        <translation>+45/-45 eşleştirmesi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="551"/>
        <source>Angle Distribution</source>
        <translation>Açı dağılımı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="552"/>
        <source>Buckling Placement</source>
        <translation>Burkulma yerleşimi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="553"/>
        <source>Surface Angle Preference</source>
        <translation>Yüzey açı tercihi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="554"/>
        <source>Drop-Off Strategy</source>
        <translation>Drop-Off Stratejisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="555"/>
        <source>Keeps the laminate mirrored about the mid-plane so the stacking sequence stays symmetric above and below the center.</source>
        <translation>Laminatın merkezinin üstünde ve altında istif dizilimi simetrik kalsın diye orta-düzlem aynalamasını korur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="556"/>
        <source>Limits orientation jumps between neighboring plies so adjacent layers do not change angle too abruptly.</source>
        <translation>Komşu katmanlar arasındaki açı geçişini sınırlar; bitişik katmanlarda ani yön değişimini engeller.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="557"/>
        <source>Controls the allowed order of the first two outer plies on each laminate face.</source>
        <translation>Her laminat yüzündeki ilk iki dış katmanın izinli sıralamasını kontrol eder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="558"/>
        <source>Keeps ply drops away from the first N rows beneath each surface.</source>
        <translation>Her yüzeyin altındaki ilk N satırda drop oluşmasını engeller.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="559"/>
        <source>Keeps ply drops away from rows closest to the mid-plane.</source>
        <translation>Orta düzleme en yakın satırlarda drop oluşmasını engeller.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="560"/>
        <source>Caps how many consecutive plies may use the same angle.</source>
        <translation>Aynı açının art arda kaç katmanda kullanılabileceğini sınırlar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="561"/>
        <source>Adds penalty when the same angle appears in adjacent plies.</source>
        <translation>Aynı açı komşu katmanlarda tekrar ettiğinde ceza ekler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="562"/>
        <source>Steers the stacking sequence toward lower interlaminar shear stress.</source>
        <translation>Dizilimi daha düşük katmanlar arası kayma gerilmesine doğru yönlendirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="563"/>
        <source>Prefers neighboring +45/-45 twin pairs to reduce coupling effects.</source>
        <translation>Bağlaşım etkisini azaltmak için komşu +45/-45 ikiz çiftlerini tercih eder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="564"/>
        <source>Encourages a more even distribution of orientations through the laminate.</source>
        <translation>Yönelimlerin laminat boyunca daha dengeli dağılmasını teşvik eder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="565"/>
        <source>Places buckling-sensitive plies where surface support is stronger.</source>
        <translation>Burkulmaya duyarlı katmanları yüzey desteğinin daha güçlü olduğu konumlara yerleştirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="566"/>
        <source>Keeps selected angles closer to the surfaces to steer lateral bending behavior.</source>
        <translation>Seçilen açıları yüzeye daha yakın tutarak yanal eğilme davranışını yönlendirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="567"/>
        <source>Scores ply-drop patterns so the laminate avoids undesirable drop-front shapes.</source>
        <translation>İstenmeyen drop-front şekillerini azaltmak için drop desenlerini puanlar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="568"/>
        <source>Use HARD when manufacturing or certification requires exact mirror symmetry around the laminate center.</source>
        <translation>Üretim veya sertifikasyon gereği laminat merkezinde tam ayna simetrisi isteniyorsa Katı modu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="569"/>
        <source>Use SOFT only for exploratory runs where a near-symmetric result is acceptable.</source>
        <translation>Yaklaşık simetrik bir sonucun yeterli olduğu keşif amaçlı çalıştırmalarda yalnızca Yumuşak modu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="570"/>
        <source>Lower limits reduce abrupt angle jumps; 45 degrees is a conservative default for many stacks.</source>
        <translation>Daha düşük limitler ani açı sıçramalarını azaltır; 45 derece birçok dizilim için korumacı bir varsayılandır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="571"/>
        <source>Enable +45/-45 adjacency only if you intentionally want to preserve the common twin-pair behavior.</source>
        <translation>+45/-45 komşuluğunu yalnızca yaygın ikiz-çift davranışını bilinçli olarak korumak istiyorsanız açın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="572"/>
        <source>This rule checks only the first two plies on each outer face, not the whole laminate.</source>
        <translation>Bu kural tüm laminatı değil, her dış yüzdeki ilk iki katmanı kontrol eder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="573"/>
        <source>Keep at least one surface order enabled, or the rule becomes impossible to satisfy.</source>
        <translation>En az bir yüzey sıralamasını açık tutun; aksi halde kuralın sağlanması imkânsız olur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="574"/>
        <source>Use this when outer-skin continuity, appearance, or damage tolerance matters near the surface.</source>
        <translation>Yüzeye yakın bölgede dış kabuk sürekliliği, görünüm veya hasar toleransı önemliyse bunu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="575"/>
        <source>Increase the protected row count to push drops deeper into the laminate.</source>
        <translation>Drop&apos;ları daha iç bölgeye itmek için korunan satır sayısını artırın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="576"/>
        <source>Use this when the core zone around the symmetry line should remain uninterrupted.</source>
        <translation>Simetri çizgisi çevresindeki çekirdek bölgenin kesintisiz kalması gerekiyorsa bunu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="577"/>
        <source>Linear profile makes drops closest to the mid-plane more expensive than drops farther away.</source>
        <translation>Linear profil, orta-düzleme en yakın drop&apos;ları daha uzaktakilerden daha ağır cezalandırır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="578"/>
        <source>Smaller limits force more orientation mixing; larger limits allow longer same-angle blocks.</source>
        <translation>Daha küçük limitler daha fazla yönelim karışımı zorlar; daha büyük limitler daha uzun aynı-açı bloklarına izin verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="579"/>
        <source>Use this when repeated neighbors are undesirable but do not need to be forbidden outright.</source>
        <translation>Tekrarlayan komşu açıların tamamen yasaklanması gerekmiyor ama azaltılması isteniyorsa bunu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="580"/>
        <source>Useful when through-thickness shear transfer matters and smoother angle transitions are preferred.</source>
        <translation>Kalınlık boyunca kayma aktarımı önemliyse ve daha yumuşak açı geçişleri tercih ediliyorsa kullanışlıdır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="581"/>
        <source>This rule rewards nearby +45/-45 twins because that pairing usually reduces extension-bending coupling.</source>
        <translation>Bu kural, yakın +45/-45 ikizlerini ödüllendirir; çünkü bu eşleşme genelde uzama-eğilme bağlaşımını azaltır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="582"/>
        <source>Use this to stop one orientation from dominating too much of the laminate.</source>
        <translation>Tek bir yönelimin laminata fazla baskın olmasını engellemek için bunu kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="583"/>
        <source>Higher distance power penalizes buckling-sensitive plies more strongly as they move away from the surface.</source>
        <translation>Distance power arttıkça, burkulmaya duyarlı katmanlar yüzeyden uzaklaştığında daha ağır cezalandırılır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="584"/>
        <source>Select only the orientations that truly need to stay near the surface for the intended bending response.</source>
        <translation>Hedef eğilme davranışı için gerçekten yüzeye yakın kalması gereken yönelimleri seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="585"/>
        <source>Choose the strategy that most directly penalizes the drop-front shape you want to avoid.</source>
        <translation>Kaçınmak istediğiniz drop-front şeklini en doğrudan cezalandıran stratejiyi seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="586"/>
        <source>Overall weight sets importance; sub-weights tune which geometric pattern matters more.</source>
        <translation>Genel ağırlık önem düzeyini belirler; alt ağırlıklar ise hangi geometrik desenin daha baskın olacağını ayarlar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="587"/>
        <source>Only when mirrored rows are active</source>
        <translation>Yalnızca aynalı satırlar aktifken</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="588"/>
        <source>Gate by row activity</source>
        <translation>Satır aktivitesine göre uygula</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="589"/>
        <source>If enabled, the symmetry penalty is applied only when the mirrored rows are active in at least one panel.</source>
        <translation>Açıksa, simetri cezası yalnızca aynalı satırlar en az bir panelde aktifken uygulanır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="590"/>
        <source>Maximum orientation jump (deg)</source>
        <translation>Maksimum açı geçişi (deg)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="591"/>
        <source>Largest allowed angle change between neighboring plies. Example: 45 blocks a 0 to 90 jump and is stricter than 90.</source>
        <translation>Komşu katmanlar arasında izin verilen en büyük açı sıçraması. Örnek: 45 değeri, 0 ile 90 arasındaki geçişi engeller ve 90&apos;dan daha sıkıdır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="592"/>
        <source>Allow +45/-45 twin pair</source>
        <translation>+45/-45 ikiz çiftine izin ver</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="593"/>
        <source>Allow +45 / -45 pair</source>
        <translation>+45 / -45 çifti izinli</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="594"/>
        <source>Allows adjacent +45 and -45 plies even when the maximum angle change is 45 degrees.</source>
        <translation>Maksimum açı geçişi 45 derece olsa bile komşu +45 ve -45 katmanlara izin verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="595"/>
        <source>Allow +45 then -45</source>
        <translation>+45&apos;e izin ver, sonra -45</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="596"/>
        <source>Allows the first outer ply to be +45 and the second outer ply to be -45.</source>
        <translation>İlk dış katmanın +45, ikinci dış katmanın -45 olmasına izin verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="597"/>
        <source>Allow -45 then +45</source>
        <translation>-45&apos;e izin ver, sonra +45</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="598"/>
        <source>Allows the first outer ply to be -45 and the second outer ply to be +45.</source>
        <translation>İlk dış katmanın -45, ikinci dış katmanın +45 olmasına izin verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="599"/>
        <source>Protected surface rows</source>
        <translation>Korunan yüzey satırları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="600"/>
        <source>Number of rows counted inward from each surface where ply drops should be avoided.</source>
        <translation>Her yüzeyden içeri doğru sayılan ve drop&apos;tan kaçınılması gereken satır sayısı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="601"/>
        <source>Penalty profile</source>
        <translation>Penaltı profili</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="602"/>
        <source>Linear penalizes rows near the surface more strongly. Flat gives the same penalty to every protected row.</source>
        <translation>Linear, yüzeye yakın satırları daha ağır cezalandırır. Flat ise her korunan satıra aynı cezayı verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="603"/>
        <source>Protected mid-plane rows</source>
        <translation>Korunan orta-düzlem satırları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="604"/>
        <source>Number of rows nearest the mid-plane where ply drops should be avoided.</source>
        <translation>Orta düzleme en yakın ve drop&apos;tan kaçınılması gereken satır sayısı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="605"/>
        <source>Linear penalizes rows closest to the mid-plane more strongly. Flat keeps the penalty uniform.</source>
        <translation>Linear, orta-düzleme en yakın satırları daha ağır cezalandırır. Flat ise cezayı eşit tutar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="606"/>
        <source>Maximum same-angle run length</source>
        <translation>Maksimum aynı-açı blok uzunluğu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="607"/>
        <source>Largest number of consecutive plies allowed to use the same orientation.</source>
        <translation>Aynı yönelimi kullanabilen en uzun ardışık katman sayısı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="608"/>
        <source>Penalty method</source>
        <translation>Ceza yöntemi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="609"/>
        <source>Selects which internal scoring method is used for the same-angle adjacency penalty.</source>
        <translation>Aynı-açı komşuluğu cezasında hangi iç puanlama yönteminin kullanılacağını seçer.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="610"/>
        <source>Maximum tracked run length</source>
        <translation>Maksimum izlenen blok uzunluğu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="611"/>
        <source>Higher values track longer same-angle runs but can increase objective size and solve cost.</source>
        <translation>Daha yüksek değerler daha uzun aynı-açı bloklarını izler; ancak hedef büyüklüğünü ve çözüm maliyetini artırabilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="612"/>
        <source>Distance power</source>
        <translation>Mesafe gücü</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="613"/>
        <source>Controls how quickly the penalty grows as a targeted ply moves away from the surface.</source>
        <translation>Hedef katman yüzeyden uzaklaştıkça cezanın ne kadar hızlı büyüyeceğini belirler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="614"/>
        <source>Ignore first surface layers</source>
        <translation>İlk yüzey katmanlarını yok say</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="615"/>
        <source>Skips the first N surface layers when applying the buckling placement penalty.</source>
        <translation>Burkulma yerleşim cezası uygulanırken ilk N yüzey katmanını atlar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="616"/>
        <source>Preferred surface orientations</source>
        <translation>Tercih edilen yüzey yönelimleri</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="617"/>
        <source>Orientations selected here are preferred near the surfaces; the rule penalizes them when they move inward.</source>
        <translation>Burada seçilen yönelimler yüzeye yakın tercih edilir; içeri kaydıklarında kural ceza uygular.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="618"/>
        <source>Linear</source>
        <translation>Doğrusal</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="619"/>
        <source>Flat</source>
        <translation>Düz</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="620"/>
        <source>Legacy</source>
        <translation>Miras</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="621"/>
        <source>Banded Lexi</source>
        <translation>Şeritli Lexi</translation>
    </message>
</context>
<context>
    <name>RuleSetPanel</name>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1640"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2896"/>
        <source>Rule Set</source>
        <translation>Kural Seti</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1647"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2900"/>
        <source>Drop-Off Strategy</source>
        <translation>Bırakma Stratejisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1658"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1929"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1944"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2904"/>
        <source>Enabled</source>
        <translation>Etkinleştirilmiş</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1661"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2908"/>
        <source>Enable:</source>
        <translation>Etkinleştir:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1696"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2911"/>
        <source>Drop-Off Strategy:</source>
        <translation>Bırakma Stratejisi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1718"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2915"/>
        <source>Weight:</source>
        <translation>Ağırlık:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1721"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2927"/>
        <source>Valley Count Weight:</source>
        <translation>Vadi Sayısı Ağırlığı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1729"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2929"/>
        <source>Valley Depth Weight:</source>
        <translation>Vadi Derinliği Ağırlığı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1738"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2931"/>
        <source>Angle Valley Count Weight:</source>
        <translation>Açı Vadi Sayısı Ağırlığı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1748"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2933"/>
        <source>Angle Valley Depth Weight:</source>
        <translation>Açı Vadi Derinliği Ağırlığı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1759"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2935"/>
        <source>Cross Boundary Weight:</source>
        <translation>Sınırlar Arası Ağırlık:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1769"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2937"/>
        <source>Order Window Size:</source>
        <translation>Sıra Penceresi Boyutu:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1803"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2902"/>
        <source>Rule Details</source>
        <translation>Kural Ayrıntıları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1864"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2898"/>
        <source>TEST LAB</source>
        <translation>TEST LAB</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1929"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1946"/>
        <source>Disabled</source>
        <translation>Devre Dışı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1974"/>
        <source>Soft</source>
        <translation>Yumuşak</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1975"/>
        <source>Hard</source>
        <translation>Zor</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1978"/>
        <source>Yes</source>
        <translation>Evet</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1978"/>
        <source>No</source>
        <translation>Hayır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="1996"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1998"/>
        <source>None</source>
        <translation>Hiçbiri</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2006"/>
        <source>Hard: the solver rejects any solution that breaks this rule.</source>
        <translation>Katı: Çözücü bu kuralı ihlal eden her çözümü reddeder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2007"/>
        <source>Soft: the solver may keep a violation, but it adds penalty using the selected weight.</source>
        <translation>Yumuşak: Çözücü ihlali tolere edebilir; ancak seçilen ağırlığa göre ceza ekler.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2010"/>
        <source>This rule is available only in Hard mode; any violation makes the solution infeasible.</source>
        <translation>Bu kural yalnızca Katı modda kullanılabilir; herhangi bir ihlal çözümü uygulanamaz hale getirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2012"/>
        <source>This rule is available only in Soft mode; increasing weight makes the preference stronger.</source>
        <translation>Bu kural yalnızca Yumuşak modda kullanılabilir; ağırlık arttıkça tercih daha güçlü uygulanır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2018"/>
        <source>This rule has no user parameters.</source>
        <translation>Bu kuralın kullanıcı parametresi yoktur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2036"/>
        <source>{label} ({key}): {detail}</source>
        <translation>{label} ({key}): {detail}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2044"/>
        <source>{label} ({key}): This parameter changes how aggressively the rule is applied.</source>
        <translation>{label} ({key}): Bu parametre, kuralın ne kadar agresif uygulanacağını değiştirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2062"/>
        <source>Available choices: {options}</source>
        <translation>Kullanılabilir seçenekler: {options}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2070"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2303"/>
        <source>Enabled: {value}</source>
        <translation>Etkin: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2073"/>
        <source>Mode: {value}</source>
        <translation>Mod: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2079"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2311"/>
        <source>Weight: {value}</source>
        <translation>Ağırlık: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2100"/>
        <source>{label}: {value}</source>
        <translation>{label}: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2195"/>
        <source>{desc} Click for a plain-language explanation, parameter meanings, and the active setting.</source>
        <translation>{desc} Açık anlatımı, parametre anlamlarını ve geçerli ayarı görmek için tıklayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2197"/>
        <source>Open the full rule explanation.</source>
        <translation>Kuralın tam açıklamasını açın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2199"/>
        <source>{name} - Rule Details</source>
        <translation>{name} - Kural Ayrıntıları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2201"/>
        <source>This help explains the intent of the selected rule, how Hard and Soft modes behave, what each parameter changes, and which values are active right now.</source>
        <translation>Bu yardım, seçili kuralın amacını, Hard ve Soft modlarının nasıl davrandığını, her parametrenin neyi değiştirdiğini ve şu an hangi değerlerin aktif olduğunu açıklar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2205"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2270"/>
        <source>Purpose:</source>
        <translation>Amaç:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2207"/>
        <source>Hard / Soft behavior:</source>
        <translation>Katı / Yumuşak davranışı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2212"/>
        <source>Practical notes:</source>
        <translation>Pratik notlar:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2216"/>
        <source>Parameters:</source>
        <translation>Parametreler:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2224"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2300"/>
        <source>Current selection:</source>
        <translation>Geçerli seçim:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2227"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2321"/>
        <source>Technical keys:</source>
        <translation>Teknik anahtarlar:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2228"/>
        <source>Rule ID: {rule_id}</source>
        <translation>Kural ID: {rule_id}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2232"/>
        <source>Technical parameter schema:</source>
        <translation>Teknik parametre şeması:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2237"/>
        <source>Technical parameter schema: none</source>
        <translation>Teknik parametre şeması: yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2241"/>
        <source>Turn the rule on or off, choose Hard or Soft behavior, then tune its parameters if needed.</source>
        <translation>Kuralı açın veya kapatın, Hard ya da Soft davranışı seçin, sonra gerekirse parametrelerini ayarlayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2244"/>
        <source>Hover shows a short summary. Click opens the full explanation together with the technical keys used by the configuration.</source>
        <translation>Üzerine gelince kısa özet görünür. Tıklayınca tam açıklama ve yapılandırmada kullanılan teknik anahtarlar açılır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2251"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="2345"/>
        <source>At a glance</source>
        <translation>İlk bakışta</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2260"/>
        <source>{desc} Click for strategy meanings, parameter effects, and the active setting.</source>
        <translation>{desc} Strateji anlamlarını, parametre etkilerini ve geçerli ayarı görmek için tıklayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2262"/>
        <source>Open the Drop-Off strategy explanation.</source>
        <translation>Drop-Off stratejisi açıklamasını açın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2264"/>
        <source>Drop-Off Strategy - Rule Details</source>
        <translation>Drop-Off Stratejisi - Kural Ayrıntıları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2266"/>
        <source>This help explains what each Drop-Off strategy tries to improve, how the weights affect scoring, and which strategy is selected right now.</source>
        <translation>Bu yardım, her Drop-Off stratejisinin neyi iyileştirmeye çalıştığını, ağırlıkların puanlamayı nasıl etkilediğini ve şu an hangi stratejinin seçili olduğunu açıklar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2272"/>
        <source>How to read it:</source>
        <translation>Nasıl okunur:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2275"/>
        <source>Strategies:</source>
        <translation>Stratejiler:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2278"/>
        <source>Available strategy IDs: FAST, SAWTOOTH, SAWTOOTH_ANGLE, PLY_DROP_ALTERNATION, SAME_ANGLE_ORDER_BREAK.</source>
        <translation>Kullanılabilir strateji ID&apos;leri: FAST, SAWTOOTH, SAWTOOTH_ANGLE, PLY_DROP_ALTERNATION, SAME_ANGLE_ORDER_BREAK.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2285"/>
        <source>{strategy}: {label}</source>
        <translation>{strategy}: {label}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2291"/>
        <source>Meaning: {detail}</source>
        <translation>Anlamı: {detail}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2297"/>
        <source>Parameter schema: valley_count_weight[int 0..100], valley_depth_weight[int 0..100], angle_valley_count_weight[int 0..100], angle_valley_depth_weight[int 0..100], cross_boundary_weight[int 0..100], same_angle_order_window[int 3..100].</source>
        <translation>Parametre şeması: valley_count_weight[int 0..100], valley_depth_weight[int 0..100], angle_valley_count_weight[int 0..100], angle_valley_depth_weight[int 0..100], cross_boundary_weight[int 0..100], same_angle_order_window[int 3..100].</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2304"/>
        <source>Strategy: {value}</source>
        <translation>Strateji: {value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2315"/>
        <source>Sub-weights: {params}</source>
        <translation>Alt ağırlıklar: {params}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2322"/>
        <source>Rule ID: Drop-Off Strategy</source>
        <translation>Kural ID: Drop-Off Strategy</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2323"/>
        <source>Current technical strategy_id={value}</source>
        <translation>Geçerli teknik strategy_id={value}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2328"/>
        <source>Raw strategy params={params}</source>
        <translation>Ham strateji parametreleri={params}</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2335"/>
        <source>Choose the strategy that best matches the drop-front pattern you want to avoid, then tune the overall weight and sub-weights.</source>
        <translation>Kaçınmak istediğiniz drop-front desenine en iyi uyan stratejiyi seçin, sonra genel ağırlığı ve alt ağırlıkları ayarlayın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2338"/>
        <source>Hover shows a short summary. Click opens the full strategy explanation with the technical keys used by the configuration.</source>
        <translation>Üzerine gelince kısa özet görünür. Tıklayınca tam strateji açıklaması ve yapılandırmada kullanılan teknik anahtarlar açılır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2874"/>
        <source>FAST: Basic anti-packaging guard</source>
        <translation>FAST: Temel paketlenme karşıtı koruma</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2875"/>
        <source>Lightweight option that mainly discourages adjacent drops, with optional surface protection.</source>
        <translation>Hafif bir seçenektir; ağırlıklı olarak bitişik drop&apos;ları azaltır ve isteğe bağlı yüzey koruması sağlar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2878"/>
        <source>SAWTOOTH: Anti-staircase distribution</source>
        <translation>SAWTOOTH: Merdiven etkisi karşıtı dağılım</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2879"/>
        <source>Discourages staircase-shaped drop fronts across boundaries while also checking packaging and surface protection.</source>
        <translation>Sınırlar boyunca merdiven biçimli drop-front desenlerini azaltır; paketlenme ve yüzey korumasını da gözetir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2882"/>
        <source>SAWTOOTH_ANGLE: Per-angle anti-staircase (recommended)</source>
        <translation>SAWTOOTH_ANGLE: Açı bazlı merdiven karşıtı dağılım (önerilen)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2883"/>
        <source>Builds on SAWTOOTH and also prefers jagged valleys inside each angle family (0/90/+45/-45).</source>
        <translation>SAWTOOTH üzerine kurulur ve her açı ailesi içinde (0/90/+45/-45) dişli vadileri tercih eder.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2886"/>
        <source>PLY_DROP_ALTERNATION: Alternate same-angle drops</source>
        <translation>PLY_DROP_ALTERNATION: Aynı-açı drop&apos;larını dönüşümlü yap</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2887"/>
        <source>Prioritizes alternating drop positions for the same angle across neighboring boundaries.</source>
        <translation>Komşu sınırlar boyunca aynı açı için drop konumlarının dönüşümlü olmasına öncelik verir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2890"/>
        <source>SAME_ANGLE_ORDER_BREAK: Break monotonic same-angle order</source>
        <translation>SAME_ANGLE_ORDER_BREAK: Monoton aynı-açı sırasını kır</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="2891"/>
        <source>Breaks repeated row ordering for the same angle inside a configurable window, then applies same-angle alternation and surface protection.</source>
        <translation>Aynı açı için tekrar eden satır düzenini ayarlanabilir pencere içinde kırar; ardından aynı-açı alternasyonunu ve yüzey korumasını uygular.</translation>
    </message>
</context>
<context>
    <name>RuleWidget</name>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="916"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="925"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1323"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1326"/>
        <source>Hard</source>
        <translation>Zor</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="917"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="930"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1324"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1326"/>
        <source>Soft</source>
        <translation>Yumuşak</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/rule_panel.py" line="942"/>
        <location filename="../sst/ui/panels/rule_panel.py" line="1330"/>
        <source>Weight:</source>
        <translation>Ağırlık:</translation>
    </message>
</context>
<context>
    <name>SettingsDialog</name>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="132"/>
        <source>Settings</source>
        <translation>Ayarlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="133"/>
        <source>Configure UI preferences for this workspace.</source>
        <translation>Bu çalışma alanı için kullanıcı arayüzü tercihlerini yapılandırın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="134"/>
        <source>Developer Mode</source>
        <translation>Geliştirici Modu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="135"/>
        <source>Show Console</source>
        <translation>Konsolu Göster</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="136"/>
        <source>Theme:</source>
        <translation>Tema:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="137"/>
        <source>Language:</source>
        <translation>Dil:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="138"/>
        <source>Rule Weight Maximum:</source>
        <translation>Kural Ağırlık Üst Sınırı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/settings_dialog.py" line="139"/>
        <source>Top-N:</source>
        <translation>En İyi N:</translation>
    </message>
</context>
<context>
    <name>SolutionEditDialog</name>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="475"/>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="872"/>
        <source>Select two cells to swap them.</source>
        <translation>Yer değiştirmek için iki hücre seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="477"/>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="874"/>
        <source>Select two row headers to swap full rows.</source>
        <translation>Tüm satırları yer değiştirmek için iki satır başlığı seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="479"/>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="876"/>
        <source>Select two column headers to swap full columns.</source>
        <translation>Tüm sütunları yer değiştirmek için iki sütun başlığı seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="483"/>
        <source>Cell clicks are only active in Cell mode.</source>
        <translation>Hücre tıklamaları yalnızca Hücre modunda etkindir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="489"/>
        <source>Row selection is only active in Row mode.</source>
        <translation>Satır seçimi yalnızca Satır modunda etkindir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="495"/>
        <source>Column selection is only active in Column mode.</source>
        <translation>Sütun seçimi yalnızca Sütun modunda etkindir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="505"/>
        <source>First cell selected. Choose the second cell to swap.</source>
        <translation>İlk hücre seçildi. Yer değiştirmek için ikinci hücreyi seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="510"/>
        <source>First row selected. Choose the second row to swap.</source>
        <translation>İlk satır seçildi. Yer değiştirmek için ikinci satırı seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="515"/>
        <source>First column selected. Choose the second column to swap.</source>
        <translation>İlk sütun seçildi. Yer değiştirmek için ikinci sütunu seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="523"/>
        <source>The second selection must match the first selection type.</source>
        <translation>İkinci seçim, ilk seçimin türüyle aynı olmalıdır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="530"/>
        <source>Choose a different target for the swap.</source>
        <translation>Yer değiştirme için farklı bir hedef seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="546"/>
        <source>Cells swapped. Audit is refreshing.</source>
        <translation>Hücreler yer değiştirdi. Audit yenileniyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="557"/>
        <source>Rows swapped. Audit is refreshing.</source>
        <translation>Satırlar yer değiştirdi. Audit yenileniyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="566"/>
        <source>Columns swapped. Audit is refreshing.</source>
        <translation>Sütunlar yer değiştirdi. Audit yenileniyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="578"/>
        <source>Refresh queued…</source>
        <translation>Yenileme kuyruğa alındı…</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="580"/>
        <source>Refreshing audit…</source>
        <translation>Audit yenileniyor…</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="624"/>
        <source>Audit updated</source>
        <translation>Audit güncellendi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="628"/>
        <source>Audit failed</source>
        <translation>Audit başarısız oldu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="630"/>
        <source>Failed to refresh the audit: {error}</source>
        <translation>Audit yenilenemedi: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="649"/>
        <source>Current audit: {pass_count} PASS, {warn_count} WARN, {fail_count} FAIL. Critical findings: {critical_count}.</source>
        <translation>Güncel audit: {pass_count} PASS, {warn_count} WARN, {fail_count} FAIL. Kritik bulgu: {critical_count}.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="666"/>
        <source>Improved</source>
        <translation>İyileşti</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="667"/>
        <source>Worsened</source>
        <translation>Kötüleşti</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="669"/>
        <source>Changed</source>
        <translation>Değişti</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="720"/>
        <source>Score: {score:.2f} ({status})</source>
        <translation>Puan: {score:.2f} ({status})</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="727"/>
        <source>Delta: {delta:+.2f} | Findings: {count}</source>
        <translation>Delta: {delta:+.2f} | Bulgular: {count}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="759"/>
        <source>Rule</source>
        <translation>Kural</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="760"/>
        <source>Severity</source>
        <translation>Önem</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="761"/>
        <source>Message</source>
        <translation>Mesaj</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="762"/>
        <source>Cells</source>
        <translation>Hücreler</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="787"/>
        <source>Validation</source>
        <translation>Doğrulama</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="814"/>
        <source>Baseline layout restored. Audit is refreshing.</source>
        <translation>Başlangıç yerleşimi geri yüklendi. Audit yenileniyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="831"/>
        <source>Edit Solution</source>
        <translation>Çözümü Düzenle</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="835"/>
        <source>Manual Solution Editor — {label}</source>
        <translation>Manuel Çözüm Düzenleyicisi — {label}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="838"/>
        <source>Manual Solution Editor</source>
        <translation>Manuel Çözüm Düzenleyicisi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="842"/>
        <source>Choose Cell, Row, or Column mode. The first and second selections must match, and the selected items will be swapped.</source>
        <translation>Hücre, Satır veya Sütun modunu seçin. İlk ve ikinci seçim aynı türde olmalı; seçilen öğeler yer değiştirir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="846"/>
        <source>Cell</source>
        <translation>Hücre</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="847"/>
        <source>Row</source>
        <translation>Satır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="848"/>
        <source>Column</source>
        <translation>Sütun</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="854"/>
        <source>Swap Mode</source>
        <translation>Değişim Modu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="856"/>
        <source>Audit summary will appear here.</source>
        <translation>Audit özeti burada gösterilecek.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="859"/>
        <source>Per-Rule Audit</source>
        <translation>Kural Bazlı Audit</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="861"/>
        <source>Why Score Changed</source>
        <translation>Puan Neden Değişti?</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="862"/>
        <source>Findings</source>
        <translation>Bulgular</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="864"/>
        <source>Replace Selected</source>
        <translation>Seçileni Değiştir</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="866"/>
        <source>Save As Variant</source>
        <translation>Varyant Olarak Kaydet</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="868"/>
        <source>Reset</source>
        <translation>Sıfırla</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/solution_edit_dialog.py" line="870"/>
        <source>Cancel</source>
        <translation>İptal</translation>
    </message>
</context>
<context>
    <name>SolveModePanel</name>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="70"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="811"/>
        <source>Solve Mode</source>
        <translation>Çözme Modu</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="76"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="812"/>
        <source>Mode</source>
        <translation>Mod</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="81"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="814"/>
        <source>Single Best (Deprecated)</source>
        <translation>Tek En İyi (Kullanımdan Kaldırıldı)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="82"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="88"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="94"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="815"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="817"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="819"/>
        <source>Deprecated. Use LIVE or TEST.</source>
        <translation>Kullanımdan kaldırıldı. Bunun yerine LIVE veya TEST kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="87"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="816"/>
        <source>Timed (Deprecated)</source>
        <translation>Zamanlanmış (Kullanımdan kaldırıldı)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="93"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="818"/>
        <source>N-Best (Deprecated)</source>
        <translation>N En İyi (Kullanımdan Kaldırıldı)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="99"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="820"/>
        <source>TEST (Stream Feasible)</source>
        <translation>TEST (Uygulanabilir Çözümleri Akışta Gösterir)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="100"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="821"/>
        <source>Objective OFF; stream every feasible solution until Stop</source>
        <translation>Amaç kapalıdır; Durdur&apos;a basılana kadar her uygulanabilir çözüm akışta gösterilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="104"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="822"/>
        <source>LIVE (Improve + Next)</source>
        <translation>LIVE (İyileştir + Sonraki)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="105"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="823"/>
        <source>Objective ON; improve until Next triggers a new run</source>
        <translation>Amaç açıktır; Sonraki yeni bir çalıştırma başlatana kadar iyileştirme sürer.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="109"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="824"/>
        <source>LIVE (Diversified)</source>
        <translation>LIVE (Çeşitlendirilmiş)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="111"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="826"/>
        <source>Same as LIVE, but bans exact repeats of prior run best solutions</source>
        <translation>LIVE ile aynıdır; ancak önceki çalıştırmaların en iyi çözümlerinin birebir tekrarını engeller.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="116"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="828"/>
        <source>LIVE (Smart)</source>
        <translation>LIVE (Akıllı)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="118"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="830"/>
        <source>Diversified LIVE with auto-next after X seconds without score improvement</source>
        <translation>Skor iyileşmesi gelmezse X saniye sonra otomatik Sonraki tetikleyen çeşitlendirilmiş LIVE.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="149"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="205"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="834"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="836"/>
        <source>No limit</source>
        <translation>Sınır yok</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="151"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="839"/>
        <source>Time Limit:</source>
        <translation>Zaman Sınırı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="158"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="179"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="221"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="840"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="842"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="847"/>
        <source>Slice Time:</source>
        <translation>Dilim Süresi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="172"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="841"/>
        <source>Total Budget:</source>
        <translation>Toplam Bütçe:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="185"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="835"/>
        <source>Auto</source>
        <translation>Otomatik</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="187"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="214"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="843"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="846"/>
        <source>Per-Attempt Cut:</source>
        <translation>Deneme Başına Kesim:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="199"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="844"/>
        <source>N Target:</source>
        <translation>N Hedef:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="207"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="845"/>
        <source>Time Budget:</source>
        <translation>Zaman Bütçesi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="226"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="837"/>
        <source>Disabled</source>
        <translation>Devre Dışı</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="227"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="848"/>
        <source>Stall Patience:</source>
        <translation>Duraklama Toleransı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="247"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="849"/>
        <source>AutoNext Time:</source>
        <translation>Otomatik Sonraki Süresi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="252"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="850"/>
        <source>AutoNext Penalty ≤</source>
        <translation>Otomatik Sonraki Cezası ≤</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="258"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="308"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="337"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="876"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="877"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="878"/>
        <source>SET</source>
        <translation>AYARLA</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="275"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="852"/>
        <source>AutoNext Time Base:</source>
        <translation>Otomatik Sonraki Temel Süresi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="280"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="855"/>
        <source>AutoNext Penalty Base ≤</source>
        <translation>Otomatik Sonraki Temel Ceza ≤</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="286"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="858"/>
        <source>AutoNext Time Step:</source>
        <translation>Otomatik Sonraki Süre Adımı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="292"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="861"/>
        <source>AutoNext Time Max:</source>
        <translation>Otomatik Sonraki Azami Süre:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="297"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="864"/>
        <source>AutoNext Penalty Step:</source>
        <translation>Otomatik Sonraki Ceza Adımı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="302"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="867"/>
        <source>AutoNext Penalty Max:</source>
        <translation>Otomatik Sonraki Azami Ceza:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="325"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="870"/>
        <source>No-Improve Time:</source>
        <translation>İyileşmesiz Süre:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="331"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="873"/>
        <source>Max Improve Time:</source>
        <translation>Maksimum İyileştirme Süresi:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="348"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="879"/>
        <source>Engine Settings</source>
        <translation>Motor Ayarları</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="356"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="880"/>
        <source>Workers:</source>
        <translation>Çalışan Sayısı:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="362"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="881"/>
        <source>Random Seed:</source>
        <translation>Rastgele Tohum:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="368"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="882"/>
        <source>Deterministic:</source>
        <translation>Deterministik:</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="379"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="487"/>
        <source>START</source>
        <translation>BAŞLAT</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="386"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="883"/>
        <source>Stop</source>
        <translation>Durdur</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="392"/>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="884"/>
        <source>Next</source>
        <translation>Sonraki</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="472"/>
        <source>SOLVING...</source>
        <translation>ÇÖZME...</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="479"/>
        <source>START TEST</source>
        <translation>TESTE BAŞLA</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="481"/>
        <source>START LIVE</source>
        <translation>LIVE BAŞLAT</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="483"/>
        <source>START LIVE (DIVERSIFIED)</source>
        <translation>LIVE BAŞLAT (ÇEŞİTLENDİRİLMİŞ)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="485"/>
        <source>START LIVE (SMART)</source>
        <translation>CANLI BAŞLAT (AKILLI)</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="491"/>
        <source>Automatically triggers Next if no improvement arrives after the first solution.</source>
        <translation>İlk çözümden sonra iyileşme gelmezse Sonraki otomatik tetiklenir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="492"/>
        <source>How Does LIVE (Smart) Work?</source>
        <translation>LIVE (Akıllı) Nasıl Çalışır?</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="494"/>
        <source>This mode first finds a solution. Then it keeps searching for a better score for a while and moves to automatic Next when needed.</source>
        <translation>Bu mod önce bir çözüm bulur. Ardından bir süre daha iyi skor arar ve gerektiğinde otomatik olarak Sonraki&apos;ye geçer.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="497"/>
        <source>1) It searches normally until the first solution is found.</source>
        <translation>1) İlk çözüm bulunana kadar normal şekilde arama yapar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="498"/>
        <source>2) Every score improvement resets the waiting timer.</source>
        <translation>2) Daha iyi bir skor geldikçe bekleme sayacı sıfırlanır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="499"/>
        <source>3) If no improvement arrives during No-Improve Time, automatic Next runs.</source>
        <translation>3) İyileşmesiz Süre boyunca iyileşme gelmezse Sonraki otomatik çalışır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="500"/>
        <source>4) If Max Improve Time expires, Next also runs.</source>
        <translation>4) Maksimum İyileştirme Süresi dolarsa Sonraki yine çalışır.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="501"/>
        <source>5) The next run applies diversity so it does not retry the exact same best result.</source>
        <translation>5) Sonraki çalıştırma, önceki en iyi çözümün aynısını tekrar denememek için çeşitlilik uygular.</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="503"/>
        <source>Quick Flow</source>
        <translation>Hızlı Akış</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="505"/>
        <source>FINDING_FIRST -&gt; First solution is found</source>
        <translation>FINDING_FIRST -&gt; İlk çözüm bulunur</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="506"/>
        <source>IMPROVING -&gt; Searches for a better score</source>
        <translation>IMPROVING -&gt; Daha iyi skor arar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="507"/>
        <source>No improvement (X sec) or max time reached -&gt; NEXT</source>
        <translation>İyileşme yok (X sn) veya azami süre doldu -&gt; SONRAKİ</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="508"/>
        <source>A new run starts with a new seed and diversity</source>
        <translation>Yeni bir tohum ve çeşitlilik ile yeni çalıştırma başlar</translation>
    </message>
    <message>
        <location filename="../sst/ui/panels/solve_mode_panel.py" line="510"/>
        <source>Tip: X is the No-Improve Time value.</source>
        <translation>İpucu: X, İyileşmesiz Süre alanındaki değerdir.</translation>
    </message>
</context>
<context>
    <name>TestPipelineDialog</name>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="127"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="527"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="529"/>
        <source>Test Lab</source>
        <translation>Test Laboratuvarı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="170"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="536"/>
        <source>Fast</source>
        <translation>Hızlı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="171"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="537"/>
        <source>Deep</source>
        <translation>Derin</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="178"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="187"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="541"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="547"/>
        <source>None</source>
        <translation>Hiçbiri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="179"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="188"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="542"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="548"/>
        <source>Soft</source>
        <translation>Yumuşak</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="180"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="189"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="543"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="549"/>
        <source>Hard</source>
        <translation>Zor</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="376"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="557"/>
        <source>Stage</source>
        <translation>Sahne</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="377"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="558"/>
        <source>Resolved By Disabling</source>
        <translation>Devre Dışı Bırakılarak Çözüldü</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="403"/>
        <source>Selected Rule Set</source>
        <translation>Seçilen Kural Seti</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="410"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="581"/>
        <source>Select a rule set to review the detected conflict and disable it directly.</source>
        <translation>Algılanan çakışmayı incelemek ve doğrudan devre dışı bırakmak için bir kural kümesi seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="472"/>
        <source>Selected Recommendation</source>
        <translation>Seçilen Öneri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="479"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="573"/>
        <source>Select a recommendation to inspect details.</source>
        <translation>Ayrıntılarını incelemek için bir öneri seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="532"/>
        <source>A responsive diagnostic workspace for feasibility checks, infeasibility tracing, and guided recovery actions.</source>
        <translation>Uygulanabilirlik kontrolleri, uygulanamazlık izlemesi ve yönlendirmeli toparlama adımları için duyarlı bir tanılama çalışma alanı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="535"/>
        <source>Depth:</source>
        <translation>Derinlik:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="539"/>
        <source>Balance:</source>
        <translation>Denge:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="545"/>
        <source>Orientation %:</source>
        <translation>Yönelim %:</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="551"/>
        <source>Run All</source>
        <translation>Tümünü Çalıştır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="552"/>
        <source>Stop</source>
        <translation>Durdur</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="553"/>
        <source>Pipeline</source>
        <translation>İş Akışı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="554"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="593"/>
        <source>Infeasibility Analysis</source>
        <translation>Uygulanamazlık Analizi</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="561"/>
        <source>Activity Log</source>
        <translation>Etkinlik Günlüğü</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="562"/>
        <source>Recommendations</source>
        <translation>Öneriler</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="567"/>
        <source>Disable Selected Rules</source>
        <translation>Seçilen Kuralları Devre Dışı Bırak</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="587"/>
        <source>Static Consistency Check</source>
        <translation>Statik Tutarlılık Kontrolü</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="590"/>
        <source>Feasibility Probe</source>
        <translation>Uygulanabilirlik Taraması</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="596"/>
        <source>Layout Advisor</source>
        <translation>Düzen Danışmanı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="599"/>
        <source>Soft Weight Advisor</source>
        <translation>Yumuşak Ağırlık Danışmanı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="617"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="703"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="879"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1052"/>
        <source>Not started.</source>
        <translation>Başlamadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="675"/>
        <source>Failed to collect latest panel/rule state: {error}</source>
        <translation>En son panel/kural durumu toplanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="681"/>
        <source>Request builder returned invalid payload.</source>
        <translation>İstek oluşturucu geçersiz veri döndürdü.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="689"/>
        <source>No request available.</source>
        <translation>İstek mevcut değil.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="711"/>
        <source>Rule</source>
        <translation>Kural</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="712"/>
        <source>Current</source>
        <translation>Mevcut</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="713"/>
        <source>Suggested</source>
        <translation>Önerilen</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="714"/>
        <source>Impact</source>
        <translation>Etki</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="715"/>
        <source>Confidence</source>
        <translation>Güven</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="716"/>
        <source>Reason</source>
        <translation>Sebep</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="721"/>
        <source>Suggestion</source>
        <translation>Öneri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="722"/>
        <source>Deviation</source>
        <translation>Sapma</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="723"/>
        <source>Changed Panels</source>
        <translation>Değiştirilen Paneller</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="724"/>
        <source>Balance</source>
        <translation>Denge</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="725"/>
        <source>Orientation</source>
        <translation>Yönelim</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="726"/>
        <source>Summary</source>
        <translation>Özet</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="745"/>
        <source>Apply Selected Counts</source>
        <translation>Seçilen Sayımları Uygula</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="747"/>
        <source>Apply Recommended Weights</source>
        <translation>Önerilen Ağırlıkları Uygula</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="755"/>
        <source>Hide Log</source>
        <translation>Günlüğü Gizle</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="755"/>
        <source>Show Log</source>
        <translation>Günlüğü Göster</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="781"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1018"/>
        <source>RUNNING</source>
        <translation>ÇALIŞIYOR</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="783"/>
        <source>DONE</source>
        <translation>TAMAMLANDI</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="785"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1022"/>
        <source>WARNING</source>
        <translation>UYARI</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="787"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1024"/>
        <source>ERROR</source>
        <translation>HATA</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="789"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1026"/>
        <source>STOPPED</source>
        <translation>DURDURULDU</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="790"/>
        <source>READY</source>
        <translation>HAZIR</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="811"/>
        <source>Status: {status}</source>
        <translation>Durum: {status}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="836"/>
        <source>Static guardrail</source>
        <translation>Statik Ön Kontrol</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="838"/>
        <source>Use the log to confirm request parsing, hard conflicts, and quick setup issues before any expensive solve begins.</source>
        <translation>Maliyetli bir çözüme başlamadan önce istek ayrıştırmasını, katı kural çakışmalarını ve hızlı kurulum sorunlarını doğrulamak için günlüğü kullanın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="843"/>
        <source>First-solution workspace</source>
        <translation>İlk Çözüm Görünümü</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="845"/>
        <source>This view prioritizes the solver log and first-solution timing. As soon as a feasible solution appears, the probe stops automatically.</source>
        <translation>Bu görünüm, çözücü günlüğüne ve ilk çözüm süresine odaklanır. Uygulanabilir bir çözüm bulunduğu anda tarama otomatik olarak durur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="850"/>
        <source>Infeasibility trace</source>
        <translation>Uygulanamazlık İzleği</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="852"/>
        <source>Inspect which hard-rule combinations were tested, then disable a selected set directly from the detail panel if you want to relax the model.</source>
        <translation>Hangi katı kural kombinasyonlarının test edildiğini inceleyin, ardından modeli gevşetmek istiyorsanız seçilen bir seti doğrudan ayrıntı panelinden devre dışı bırakın.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="857"/>
        <source>Layout suggestions</source>
        <translation>Düzen önerileri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="859"/>
        <source>Count proposals stream in continuously. Pick a candidate to inspect Balance and Orientation validation before applying it.</source>
        <translation>Kat sayısı önerileri sürekli akar. Uygulamadan önce bir adayı seçip Denge ve Yönelim doğrulamasını inceleyin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="863"/>
        <source>Weight suggestions</source>
        <translation>Ağırlık önerileri</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="865"/>
        <source>Soft-weight advice is ranked from the latest solver penalties. Review impact and confidence before applying the batch.</source>
        <translation>Yumuşak ağırlık önerileri, en son çözücü cezalarına göre sıralanır. Toplu uygulamadan önce etki ve güven düzeyini gözden geçirin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1020"/>
        <source>SUCCESS</source>
        <translation>BAŞARI</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1027"/>
        <source>IDLE</source>
        <translation>BOŞTA</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1070"/>
        <source>Run</source>
        <translation>Çalıştır</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1077"/>
        <source>Running...</source>
        <translation>Çalışıyor...</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1080"/>
        <source>Done</source>
        <translation>Tamamlandı</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1083"/>
        <source>Done (Warn)</source>
        <translation>Tamamlandı (Uyarı)</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1086"/>
        <source>Failed</source>
        <translation>Başarısız</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1089"/>
        <source>Stopped</source>
        <translation>Durduruldu</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1097"/>
        <source>First solution: waiting for feasibility probe...</source>
        <translation>İlk çözüm: uygulanabilirlik taraması bekleniyor...</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1101"/>
        <source>First solution found at {seconds:.3f}s.</source>
        <translation>İlk çözüm {seconds:.3f} sn&apos;de bulundu.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1180"/>
        <source>Select a detected rule set first.</source>
        <translation>Önce algılanan bir kural kümesini seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1185"/>
        <source>The selected entry does not expose any rule names to disable.</source>
        <translation>Seçilen giriş, devre dışı bırakılacak hiçbir kural adını göstermiyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1190"/>
        <source>Rule disable handler is not available.</source>
        <translation>Kural devre dışı bırakma işleyicisi mevcut değil.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1197"/>
        <source>Failed to disable selected rules: {error}</source>
        <translation>Seçilen kurallar devre dışı bırakılamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1203"/>
        <source>Disabled selected rules in the active Rules configuration.</source>
        <translation>Etkin Kurallar yapılandırmasında seçilen kurallar devre dışı bırakıldı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1206"/>
        <source>Selected rules were already disabled or no change was applied.</source>
        <translation>Seçilen kurallar zaten devre dışı bırakıldı veya herhangi bir değişiklik uygulanmadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1256"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1276"/>
        <source>A test step is already running.</source>
        <translation>Bir test adımı zaten çalışıyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1264"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1291"/>
        <source>Could not prepare test request.</source>
        <translation>Test isteği hazırlanamadı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1295"/>
        <source>Run All requested.</source>
        <translation>Tümünü Çalıştır istendi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1299"/>
        <source>Stop requested by user.</source>
        <translation>Kullanıcı durdurma istedi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1375"/>
        <source>Disabling {combo} resolves the infeasibility.</source>
        <translation>{combo} devre dışı bırakıldığında uygulanamazlık giderilir.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1512"/>
        <source>No recommendations available to apply.</source>
        <translation>Uygulanacak öneri yok.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1519"/>
        <source>Select a count suggestion first.</source>
        <translation>Önce bir sayım önerisi seçin.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1523"/>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1541"/>
        <source>Apply handler is not available.</source>
        <translation>Uygulama işleyicisi kullanılamıyor.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1530"/>
        <source>Failed to apply suggested counts: {error}</source>
        <translation>Önerilen sayımlar uygulanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1535"/>
        <source>Selected count suggestion applied to panels.</source>
        <translation>Seçilen sayım önerisi panellere uygulandı.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1537"/>
        <source>Selected count suggestion did not change panel counts.</source>
        <translation>Seçilen sayım önerisi panel sayımlarını değiştirmedi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1548"/>
        <source>Failed to apply recommended weights: {error}</source>
        <translation>Önerilen ağırlıklar uygulanamadı: {error}</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1553"/>
        <source>Recommended weights applied to active rules.</source>
        <translation>Etkin kurallara uygulanan önerilen ağırlıklar.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1555"/>
        <source>No rule weight was changed by recommendations.</source>
        <translation>Önerilerle hiçbir kural ağırlığı değiştirilmedi.</translation>
    </message>
    <message>
        <location filename="../sst/ui/dialogs/test_pipeline_dialog.py" line="1562"/>
        <source>Run All flow completed.</source>
        <translation>Çalıştır Tüm akış tamamlandı.</translation>
    </message>
</context>
<context>
    <name>WorkflowStepper</name>
    <message>
        <location filename="../sst/ui/widgets/workflow_stepper.py" line="71"/>
        <source>Read-only while a solve is active.</source>
        <translation>Çözüm etkinken salt okunurdur.</translation>
    </message>
    <message>
        <location filename="../sst/ui/widgets/workflow_stepper.py" line="82"/>
        <source>1 Inputs</source>
        <translation>1 Giriş</translation>
    </message>
    <message>
        <location filename="../sst/ui/widgets/workflow_stepper.py" line="83"/>
        <source>2 Rules</source>
        <translation>2 Kural</translation>
    </message>
    <message>
        <location filename="../sst/ui/widgets/workflow_stepper.py" line="84"/>
        <source>3 Solve</source>
        <translation>3 Çöz</translation>
    </message>
    <message>
        <location filename="../sst/ui/widgets/workflow_stepper.py" line="85"/>
        <source>4 Results</source>
        <translation>4 Sonuçlar</translation>
    </message>
</context>
</TS>
