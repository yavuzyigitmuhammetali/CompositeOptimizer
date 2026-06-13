from __future__ import annotations

from typing import Dict, List

from .localization import localize_text, normalize_report_language
from .types import RuleEvaluation


_RULE_GUIDANCE: Dict[str, Dict[str, Dict[str, str]]] = {
    "tr": {
        "Symmetry": {
            "definition": "Simetri kuralı, laminatın orta düzlemi etrafında aynalanmasını ister. Üst taraftaki her kat için alt tarafta aynı panel konumunda karşılık kat bulunmalıdır.",
            "expectation": "Her panelde ayna satır çiftleri aynı açı değerini taşımalıdır. Orta eksenden uzaktaki satırlarda oluşan uyumsuzluklar, mekanik davranışta daha yüksek risk oluşturduğu için daha ağır değerlendirilir.",
        },
        "Balance": {
            "definition": "Balance kuralı, +45 ve -45 kat sayılarının panel bazında dengeli olmasını zorunlu tutar.",
            "expectation": "Her panelde +45 ve -45 sayısı eşit ya da birbirine çok yakın olmalıdır. Dengesiz kalan katlar orta eksenden uzakta birikirse ceza artar.",
        },
        "OrientationPercentage": {
            "definition": "Orientation Percentage kuralı, 0, +/-45 ve 90 açı gruplarının kalınlık içindeki oran sınırlarını denetler.",
            "expectation": "Her panelde açı grup oranları kanonik alt/üst sınırlar içinde kalmalıdır. Bir grubun aşırı az veya aşırı fazla olması anizotropiyi gereksiz büyütür.",
        },
        "ExternalPlies": {
            "definition": "External Plies kuralı, dış yüzey kat seçimlerinin hasar toleransı ve performans beklentisine uygun olmasını ister.",
            "expectation": "Üst ve alt yüzeyin ilk iki katı +45/-45 ailesinden seçilmeli ve mümkünse birbirini dengeleyen çiftler halinde yerleşmelidir.",
        },
        "RegularDistribution": {
            "definition": "Regular Distribution kuralı, aynı açıdaki katların kalınlık boyunca dengeli dağılmasını kontrol eder.",
            "expectation": "Aynı açılar belli bir bölgede toplanmamalı, kalınlık boyunca daha homojen yayılmalıdır. Lokal yığınlar dayanımı bölgesel olarak bozar.",
        },
        "MaxGrouping": {
            "definition": "Max Grouping kuralı, art arda aynı açıda gelen kat sayısını sınırlar.",
            "expectation": "Önerilen üst sınır art arda 3 kat, mutlak sınır ise 4 kattır. Bu limitlerin aşılması yerel rijitlik dengesini bozabilir.",
        },
        "BucklingPlacement": {
            "definition": "Buckling Placement kuralı, burkulma davranışını iyileştirmek için +/-45 katların konumunu denetler.",
            "expectation": "+/-45 katlar mümkün olduğunca yüzeylere yakın konumlanmalıdır. Orta düzleme yakın +/-45 birikimi burkulma direncini zayıflatır.",
        },
        "LateralBending": {
            "definition": "Lateral Bending kuralı, yanal eğilme rijitliği için 90° katların yerleşimini kontrol eder.",
            "expectation": "90° katlar orta düzlemden uzak, dış bölgelere yakın dağıtılmalıdır. Merkezde yoğunlaşan 90° katlar etkisiz kalabilir.",
        },
        "Coupling": {
            "definition": "Coupling kuralı, +45/-45 komşu çiftlenmeleri ile uzama-kesme bağlaşımını azaltmayı hedefler.",
            "expectation": "+45 ve -45 katlar komşu satırlarda ters açı çiftleri oluşturmalıdır. Çiftsiz kalan katlar bağlaşım etkisini artırır.",
        },
        "InterlaminarDisorientation": {
            "definition": "Interlaminar + Disorientation kuralı, komşu kat geçişlerindeki keskin açı değişimlerini ve 0/90 komşuluklarını sınırlar.",
            "expectation": "Komşu aktif katlarda açı farkı kontrollü olmalıdır. Özellikle 0/90 doğrudan komşulukları ve 45 derece üzeri ani geçişler azaltılmalıdır.",
        },
        "DropOffStrategy": {
            "definition": "Drop-Off Strategy kuralı, drop olaylarının panel sınırları boyunca ne kadar dengeli dağıldığını değerlendirir.",
            "expectation": "Drop olayları aynı bölgede paketlenmemeli, simetri ve çiftleme kurallarıyla uyumlu ilerlemeli, sawtooth/valley davranışı tutarlı olmalıdır.",
        },
        "SurfaceDropProtection": {
            "definition": "Surface/Core Protection kuralı, dış yüzeyde ve orta düzleme yakın kritik bölgelerde DROP oluşumunu engeller.",
            "expectation": "Yüzey katmanlarında ve tanımlı çekirdek koruma satırlarında DROP olmamalıdır. Bu bölgelerdeki drop'lar hasar riskini artırır.",
        },
        "PanelValidation": {
            "definition": "Panel Validation kuralları, panel sırasını, kalınlık tutarlılığını, drop monotonluğunu ve panel bazlı kontrol koşullarını doğrular.",
            "expectation": "Panel kalınlık sırası fiziksel beklentiyle uyumlu olmalı, soldan sağa aktiflik monoton kalmalı, satır/parite/oran denetimleri tutarlı olmalıdır.",
        },
        "MaterialCouplingDiagnostics": {
            "definition": "Material Coupling Diagnostics kuralı, malzeme kartları mevcutsa ABD matrisinden türetilen A16/A26, B ve D16/D26 bağlaşım göstergelerini izler.",
            "expectation": "A16/A26 ve D16/D26 bileşenleri düşük kalmalı, B matrisi mümkün olduğunca zayıf olmalıdır. Yüksek bağlaşım, simetri, balance veya yüzey yerleşimi sorununa işaret eder.",
        },
        "_default": {
            "definition": "Bu kural, SST'nin üretim ve mekanik performans kısıtlarına uyumluluğunu denetler.",
            "expectation": "Kurala ait metrikler hedef aralıkta tutulmalı ve ihlal oluşturan bölgesel yığınlar düzeltilmelidir.",
        },
    },
    "en": {
        "Symmetry": {
            "definition": "The symmetry rule requires the laminate to be mirrored around the mid-plane. Each ply above the mid-plane should have a matching ply below it at the same panel position.",
            "expectation": "Mirror row pairs should carry the same angle value in each panel. Mismatches farther from the mid-plane are weighted more heavily due to higher structural impact.",
        },
        "Balance": {
            "definition": "The balance rule enforces panel-level equilibrium between +45 and -45 ply counts.",
            "expectation": "Each panel should keep +45 and -45 counts equal or very close. Unbalanced plies far from the mid-plane incur additional risk and higher penalty.",
        },
        "OrientationPercentage": {
            "definition": "The orientation percentage rule constrains the ratio bands of 0, +/-45, and 90 orientation groups through thickness.",
            "expectation": "Each panel should keep orientation-group ratios within canonical lower and upper limits to avoid excessive anisotropy and local stiffness bias.",
        },
        "ExternalPlies": {
            "definition": "The external plies rule checks whether outer-surface ply selections are aligned with damage tolerance and expected performance.",
            "expectation": "The first two plies on top and bottom surfaces should come from +45/-45 families and ideally form balancing pairs.",
        },
        "RegularDistribution": {
            "definition": "The regular distribution rule checks whether plies with the same angle are spread uniformly across thickness.",
            "expectation": "Identical angles should not cluster in narrow regions; they should be distributed more evenly to avoid local stiffness concentration.",
        },
        "MaxGrouping": {
            "definition": "The max grouping rule limits how many consecutive plies can carry the same angle.",
            "expectation": "Recommended upper bound is 3 consecutive plies, absolute upper bound is 4. Exceeding these values increases local response imbalance.",
        },
        "BucklingPlacement": {
            "definition": "The buckling placement rule evaluates +/-45 ply placement to improve buckling behavior.",
            "expectation": "+/-45 plies should be placed closer to surfaces when possible. Concentration near the mid-plane typically weakens buckling response.",
        },
        "LateralBending": {
            "definition": "The lateral bending rule evaluates 90-ply placement for lateral bending stiffness.",
            "expectation": "90 plies should be distributed away from the mid-plane and closer to outer regions. Heavy central concentration reduces leverage.",
        },
        "Coupling": {
            "definition": "The coupling rule aims to reduce extension-shear coupling by requiring neighboring +45/-45 pairing behavior.",
            "expectation": "+45 and -45 plies should form opposite-angle neighbor pairs; unpaired plies tend to increase coupling effects.",
        },
        "InterlaminarDisorientation": {
            "definition": "The interlaminar + disorientation rule limits abrupt angle jumps and 0/90 adjacencies between active neighboring plies.",
            "expectation": "Neighboring active plies should transition smoothly. Direct 0/90 adjacency and angle jumps above 45 degrees should be minimized.",
        },
        "DropOffStrategy": {
            "definition": "The drop-off strategy rule scores the quality of drop-event distribution across panel boundaries.",
            "expectation": "Drop events should avoid packing, preserve symmetry/pairing consistency, and maintain coherent sawtooth/valley behavior.",
        },
        "SurfaceDropProtection": {
            "definition": "The surface/core protection rule prevents DROP occurrence in critical outer-surface and near-mid-plane protected regions.",
            "expectation": "No DROP should appear in protected surface rows or designated core-protection rows because these zones are structurally sensitive.",
        },
        "PanelValidation": {
            "definition": "Panel validation rules verify panel order, thickness consistency, drop monotonic behavior, and panel-level sanity checks.",
            "expectation": "Panel thickness ordering should remain physically consistent, activity should stay monotonic across panels, and row/parity/ratio checks should stay coherent.",
        },
        "MaterialCouplingDiagnostics": {
            "definition": "The material coupling diagnostics rule evaluates ABD-derived A16/A26, B, and D16/D26 coupling indicators when material cards are available.",
            "expectation": "A16/A26 and D16/D26 should remain low and the B matrix should stay weak. Elevated coupling usually indicates symmetry, balance, or surface-placement issues.",
        },
        "_default": {
            "definition": "This rule checks SST compliance against manufacturability and structural-quality constraints.",
            "expectation": "Rule metrics should remain within target bounds and localized violation clusters should be removed.",
        },
    },
}


_RULE_RECOMMENDATIONS: Dict[str, Dict[str, List[str]]] = {
    "tr": {
        "Symmetry": [
            "Ayna satır çiftlerini panel bazında eşleyip açı farkı olan hücreleri birebir düzeltin.",
            "Orta eksenden uzak satırlardaki simetri ihlallerini önceleyin; puana etkisi daha yüksektir.",
            "Drop nedeniyle bozulan ayna eşleşmeleri için karşılık satırda kontrollü telafi katı ekleyin.",
        ],
        "Balance": [
            "+45/-45 sayılarını panel bazında eşitlenecek şekilde yeniden dağıtın.",
            "Dengesiz kalan açıları merkez yerine dış bölgelere dağıtmak yerine önce sayısal dengeyi kurun.",
            "Yeni eklenen veya silinen her +45 için karşılık -45 etkisini aynı panelde planlayın.",
        ],
        "OrientationPercentage": [
            "Aşırı yüksek grup oranını düşürmek için diğer açı gruplarından destekleyici katlar ekleyin.",
            "Aşırı düşük grup oranını, aynı panelde kontrollü eklemelerle alt sınıra yaklaştırın.",
            "Oran düzeltmesini tek bölgede toplamak yerine kalınlık boyunca yayın.",
        ],
        "ExternalPlies": [
            "Yüzeydeki ilk iki katı +45/-45 ailesine çekin ve ters açı çifti oluşturun.",
            "Üst ve alt yüzeyde aynı açı tekrarını azaltarak hasar toleransını dengeleyin.",
            "Yüzey düzeltmesi sonrası balance ve coupling metriklerini tekrar kontrol edin.",
        ],
        "RegularDistribution": [
            "Aynı açıdaki katları kalınlık boyunca daha düzenli aralıklarla yeniden yerleştirin.",
            "Lokal yığın oluşan bölgede katları komşu boşluklara dağıtarak sapmayı azaltın.",
            "Dağılım düzeltmesi yaparken max grouping limitini aşmamaya dikkat edin.",
        ],
        "MaxGrouping": [
            "Uzun art arda grupları ara açılar ile bölerek run uzunluğunu limit altına indirin.",
            "Mutlak limit üstündeki her segmenti önce parçalayın, sonra ince ayar yapın.",
            "Parçalama sonrası regular distribution ve orientation oranlarını yeniden dengeleyin.",
        ],
        "BucklingPlacement": [
            "+/-45 katları orta eksenden dış bölgelere kaydırın.",
            "Aynı panelde burkulma açısından kritik dış bölgelerde +45/-45 varlığını artırın.",
            "Yüzeye taşıma işlemi sonrası simetriyi bozmadığınızı kontrol edin.",
        ],
        "LateralBending": [
            "90° katları orta bölgeden dış bölgelere taşıyarak moment kolunu büyütün.",
            "Bir panelde 90 yoğunluğu varsa, diğer satırlara yayarak etkisini optimize edin.",
            "Bu düzeltme sırasında orientation yüzde sınırlarını koruyun.",
        ],
        "Coupling": [
            "Çiftsiz +45 veya -45 katların komşu satırına ters açı ekleyin.",
            "Aynı panelde çiftlenmeyen segmentleri önceleyip lokal coupling etkisini azaltın.",
            "Çiftleme düzeltmesini simetri ve grouping sınırlarıyla birlikte optimize edin.",
        ],
        "InterlaminarDisorientation": [
            "0/90 doğrudan komşuluklarını araya geçiş açısı koyarak kırın.",
            "45 dereceyi aşan komşu geçişleri kademeli açı dizisi ile yumuşatın.",
            "Riskli geçişleri önce dış bölgelerde değil, kritik komşu katmanlarda azaltın.",
        ],
        "DropOffStrategy": [
            "Drop event'leri aynı pencerede yığmaktan kaçının; sınırlara daha düzenli dağıtın.",
            "Ayna satır drop desenini simetrik ve eşleşme kurallarıyla uyumlu hale getirin.",
            "Valley davranışı zayıfsa sınırlar arası geçişleri daha kademeli tasarlayın.",
        ],
        "SurfaceDropProtection": [
            "Yüzey koruma satırlarındaki DROP'ları kaldırın veya daha iç satırlara taşıyın.",
            "Mid-plane koruma bölgesine gelen DROP'ları komşu uygun satırlara kaydırın.",
            "Drop kaydırma sonrasında panel monotonluğu ve drop stratejisi metriklerini yeniden kontrol edin.",
        ],
        "PanelValidation": [
            "Panel kalınlık sırasını fiziksel beklentiyle uyumlu monoton düzene alın.",
            "DROP aktiflik deseni soldan sağa bozulan satırları tek tek düzeltin.",
            "Satır açı tutarsızlıklarını azaltmak için panel bazlı açı geçişlerini eşleyin.",
        ],
        "MaterialCouplingDiagnostics": [
            "A16/A26 oranı yükseldiyse panel içindeki +45/-45 dengesini ve komşu çiftlenmeyi yeniden kurun.",
            "B matrisi yükseldiyse simetriyi ve orta düzlem çevresindeki drop düzenini yeniden kontrol edin.",
            "D16/D26 yükseldiyse yüzeye yakın açı yerleşimini ve grouping kararlarını yeniden dengeleyin.",
        ],
        "_default": [
            "İhlal hücrelerini panel-satır bazında önceliklendirip kademeli düzeltme uygulayın.",
            "Düzeltme sonrası etkileşen kuralları birlikte yeniden değerlendirin.",
            "Her iterasyonda büyük yapısal değişiklik yerine kontrollü mikro değişiklik yapın.",
        ],
    },
    "en": {
        "Symmetry": [
            "Match mirror-row pairs panel by panel and correct every angle mismatch directly.",
            "Prioritize symmetry violations farther from the mid-plane because they carry higher scoring impact.",
            "If drop events break mirrored structure, add controlled compensating plies on counterpart rows.",
        ],
        "Balance": [
            "Re-distribute +45/-45 plies so each panel approaches numerical balance.",
            "Before positional tuning, remove pure count imbalance between +45 and -45 families.",
            "For every inserted or removed +45, plan the opposite-angle effect in the same panel.",
        ],
        "OrientationPercentage": [
            "Reduce overrepresented orientation groups by introducing supporting plies from other groups.",
            "Raise underrepresented groups to the minimum threshold with controlled additions.",
            "Spread ratio corrections through thickness instead of stacking fixes in a single region.",
        ],
        "ExternalPlies": [
            "Move the first two outer-surface plies into +45/-45 families and form opposite-angle pairs.",
            "Avoid repeated identical angles on top/bottom surfaces to improve damage tolerance.",
            "Re-check balance and coupling metrics after surface-oriented adjustments.",
        ],
        "RegularDistribution": [
            "Re-position same-angle plies with more regular spacing through thickness.",
            "Break local clusters by moving plies toward neighboring sparse regions.",
            "When improving distribution, keep max-grouping limits satisfied.",
        ],
        "MaxGrouping": [
            "Split long same-angle runs with transition angles to bring run length below limits.",
            "Handle absolute-limit violations first, then perform fine balancing.",
            "After splitting runs, rebalance distribution and orientation-ratio metrics.",
        ],
        "BucklingPlacement": [
            "Shift +/-45 plies away from the mid-plane toward outer regions.",
            "Increase +/-45 presence at outer layers for panels with buckling sensitivity.",
            "After relocation, confirm that symmetry constraints remain satisfied.",
        ],
        "LateralBending": [
            "Move 90 plies from central region toward outer regions to increase bending leverage.",
            "If 90 plies are over-concentrated, spread them across suitable rows.",
            "Preserve orientation-ratio bounds while applying this adjustment.",
        ],
        "Coupling": [
            "Add opposite-angle neighbors for unpaired +45 or -45 plies.",
            "Prioritize unpaired segments that dominate local coupling response.",
            "Co-optimize pairing corrections with symmetry and grouping constraints.",
        ],
        "InterlaminarDisorientation": [
            "Break direct 0/90 adjacency by inserting transition-angle plies.",
            "Smooth angle jumps above 45 degrees with gradual transition sequences.",
            "Prioritize risky neighboring transitions in structurally sensitive regions.",
        ],
        "DropOffStrategy": [
            "Avoid drop-event packing in narrow windows; distribute drops more evenly.",
            "Restore mirror-row consistency for drop symmetry and angle pairing.",
            "If valley behavior is weak, redesign boundary transitions more gradually.",
        ],
        "SurfaceDropProtection": [
            "Remove DROP from protected surface rows or relocate those drops inward.",
            "Relocate drops away from near-mid-plane protected rows.",
            "After relocation, re-check panel monotonic and drop-strategy metrics.",
        ],
        "PanelValidation": [
            "Reorder panel thickness progression to keep physical monotonic consistency.",
            "Fix rows where left-to-right active/drop monotonic behavior is broken.",
            "Reduce row-level angle inconsistency by harmonizing panel transitions.",
        ],
        "MaterialCouplingDiagnostics": [
            "If A16/A26 rises, restore +45/-45 balance and neighboring pairing in the affected panel.",
            "If the B matrix rises, re-check symmetry and near-mid-plane drop placement.",
            "If D16/D26 rises, rebalance surface-near orientations and grouping choices.",
        ],
        "_default": [
            "Prioritize violation cells by panel-row criticality and fix in small controlled steps.",
            "Re-evaluate interacting rules together after each change set.",
            "Prefer incremental updates over large structural edits per iteration.",
        ],
    },
}


def _location_hint(evaluation: RuleEvaluation, *, language: str) -> str | None:
    for finding in evaluation.findings:
        if finding.cells:
            cell = finding.cells[0]
            row = int(cell.row) + 1
            panel = int(cell.panel) + 1
            if language == "tr":
                return f"İlk kritik odak panel P{panel}, satır {row} civarındadır."
            return f"First focus area is around panel P{panel}, row {row}."
        if finding.panels:
            panel = int(finding.panels[0]) + 1
            if language == "tr":
                return f"İlk odak panel P{panel} üzerindedir."
            return f"First focus area is on panel P{panel}."
    return None


def get_rule_guidance(rule_id: str, *, language: str) -> Dict[str, str]:
    lang = normalize_report_language(language)
    fallback_key = "en" if lang == "en" else "tr"
    by_lang = _RULE_GUIDANCE.get(lang, _RULE_GUIDANCE[fallback_key])
    guidance = dict(by_lang.get(rule_id, by_lang.get("_default", {})))
    return {
        key: localize_text(str(value), language=lang) for key, value in guidance.items()
    }


def build_rule_recommendations(
    evaluation: RuleEvaluation, *, language: str
) -> List[str]:
    lang = normalize_report_language(language)
    findings = list(evaluation.findings)
    if not findings:
        return []

    by_lang = _RULE_RECOMMENDATIONS.get(lang, _RULE_RECOMMENDATIONS["tr"])
    base = list(by_lang.get(evaluation.rule_id, by_lang.get("_default", [])))

    critical_count = sum(
        1 for item in findings if str(item.severity).lower() == "critical"
    )
    warn_count = sum(1 for item in findings if str(item.severity).lower() == "warning")
    info_count = sum(1 for item in findings if str(item.severity).lower() == "info")

    dynamic: List[str] = []
    if lang == "tr":
        dynamic.append(
            f"Bulguların dağılımı: {critical_count} kritik, {warn_count} uyarı, {info_count} bilgi. Önce kritik ihlalleri kapatın."
        )
        location = _location_hint(evaluation, language=lang)
        if location:
            dynamic.append(location)
        if float(evaluation.score_0_100) < 70.0:
            dynamic.append(
                "Bu kural skoru düşük; lokal yamalar yerine panel bazlı yeniden dağıtım yaklaşımı uygulayın."
            )
    else:
        dynamic.append(
            f"Finding distribution: {critical_count} critical, {warn_count} warning, {info_count} info. Close critical items first."
        )
        location = _location_hint(evaluation, language=lang)
        if location:
            dynamic.append(location)
        if float(evaluation.score_0_100) < 70.0:
            dynamic.append(
                "Rule score is low; prefer panel-level redistribution over tiny local patches."
            )

    out = [localize_text(item, language=lang) for item in (dynamic + base)]
    return out[:6]


__all__ = [
    "build_rule_recommendations",
    "get_rule_guidance",
]
