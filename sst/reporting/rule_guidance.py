from __future__ import annotations

from typing import Dict, List

from .localization import normalize_report_language
from .types import RuleEvaluation


_RULE_GUIDANCE: Dict[str, Dict[str, Dict[str, str]]] = {
    "tr": {
        "Symmetry": {
            "definition": "Simetri kurali, laminatin orta duzlemi etrafinda aynalanmasini ister. Ust taraftaki her ply icin alt tarafta ayni panel konumunda karsilik ply bulunmalidir.",
            "expectation": "Her panelde ayna satir ciftleri ayni aci degerini tasimaliyidir. Orta eksenden uzaktaki satirlarda olusan uyumsuzluklar, mekanik davranista daha yuksek risk olusturdugu icin daha agir degerlendirilir.",
        },
        "Balance": {
            "definition": "Balance kurali, +45 ve -45 ply miktarlarinin panel bazinda dengeli olmasini zorunlu tutar.",
            "expectation": "Her panelde +45 ve -45 sayisi esit veya olabildigince yakin olmalidir. Dengesiz kalan ply'lar orta eksenden uzakta birikirse ceza artar.",
        },
        "OrientationPercentage": {
            "definition": "Orientation Percentage kurali, 0, +/-45 ve 90 aci gruplarinin kalinlik icindeki oran sinirlarini denetler.",
            "expectation": "Her panelde aci grup oranlari kanonik alt/ust sinirlar icinde kalmalidir. Bir grubun asiri az veya asiri fazla olmasi anisotropiyi gereksiz buyutur.",
        },
        "ExternalPlies": {
            "definition": "External Plies kurali, dis yuzey ply secimlerinin hasar toleransi ve performans beklentisine uygun olmasini ister.",
            "expectation": "Ust ve alt yuzeyin ilk iki ply'si +45/-45 ailesinden secilmeli ve mumkunse birbirini dengeleyen cift sekilde yerlesmelidir.",
        },
        "RegularDistribution": {
            "definition": "Regular Distribution kurali, ayni aci ply'larinin kalinlik boyunca dengeli dagilmasini kontrol eder.",
            "expectation": "Ayni acilar belli bir bolgede toplanmamali, kalinlik boyunca daha homojen yayilmalidir. Lokal yiginlar dayanimi bolgesel olarak bozar.",
        },
        "MaxGrouping": {
            "definition": "Max Grouping kurali, ard arda ayni acida gelen ply sayisini sinirlar.",
            "expectation": "Onerilen ust sinir 3, mutlak sinir 4 ard arda ply'dir. Bu limitlerin asilmasi yerel rijitlik dengesini bozabilir.",
        },
        "BucklingPlacement": {
            "definition": "Buckling Placement kurali, burkulma davranisini iyilestirmek icin +/-45 ply konumlarini denetler.",
            "expectation": "+/-45 ply'lar mumkun oldugunca yuzeylere yakin konumlanmalidir. Orta duzleme yakin +/45 birikimi burkulma direncini zayiflatir.",
        },
        "LateralBending": {
            "definition": "Lateral Bending kurali, yanal egilme sertligi icin 90 ply yerlesimini kontrol eder.",
            "expectation": "90 ply'lar orta duzlemden uzak, dis bolgelere yakin dagitilmalidir. Merkezde yogunlasan 90 ply etkisiz kalabilir.",
        },
        "Coupling": {
            "definition": "Coupling kurali, +45/-45 komsu ciftlenmeleri ile uzama-kesme baglasimini azaltmayi hedefler.",
            "expectation": "+45 ve -45 ply'lar komsu satirlarda ters aci ciftleri olusturmalidir. Ciftsiz kalan ply coupling etkisini artirir.",
        },
        "InterlaminarDisorientation": {
            "definition": "Interlaminar + Disorientation kurali, komsu ply gecislerindeki keskin aci degisimlerini ve 0/90 komsuluklarini sinirlar.",
            "expectation": "Komsu aktif ply'larda aci farki kontrollu olmalidir. Ozellikle 0/90 dogrudan komsuluklari ve 45 derece ustu ani gecisler azaltilmalidir.",
        },
        "DropOffStrategy": {
            "definition": "Drop-Off Strategy kurali, drop olaylarinin panel sinirlari boyunca dagitim kalitesini degerlendirir.",
            "expectation": "Drop event'ler ayni bolgede paketlenmemeli, simetrik ve ciftleme kurallari ile uyumlu ilerlemeli, sawtooth/valley davranisi tutarli olmalidir.",
        },
        "SurfaceDropProtection": {
            "definition": "Surface/Core Protection kurali, dis yuzey ve mid-plane yakini kritik bolgelerde DROP olusumunu engeller.",
            "expectation": "Yuzey katmanlarinda ve tanimli core koruma satirlarinda DROP olmamalidir. Bu bolgelerdeki drop'lar hasar riski artirir.",
        },
        "PanelValidation": {
            "definition": "Panel Validation kurallari, panel sirasini, kalinlik tutarliligini, drop monotonic davranisini ve panel bazli kontrol kosullarini dogrular.",
            "expectation": "Panel kalinlik sirasi fiziksel beklenti ile uyumlu olmali, soldan saga aktiflik monotonic kalmali, satir/parite/oran denetimleri tutarli olmalidir.",
        },
        "_default": {
            "definition": "Bu kural, SST'nin uretim ve mekanik performans kisitlarina uyumlulugunu denetler.",
            "expectation": "Kurala ait metrikler hedef aralikta tutulmali ve ihlal olusturan bolgesel yiginlar duzeltilmelidir.",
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
        "_default": {
            "definition": "This rule checks SST compliance against manufacturability and structural-quality constraints.",
            "expectation": "Rule metrics should remain within target bounds and localized violation clusters should be removed.",
        },
    },
}


_RULE_RECOMMENDATIONS: Dict[str, Dict[str, List[str]]] = {
    "tr": {
        "Symmetry": [
            "Ayna satir ciftlerini panel bazinda esleyip aci farki olan hucreleri birebir duzeltin.",
            "Orta eksenden uzak satirlardaki simetri ihlallerini onceleyin; puana etkisi daha yuksektir.",
            "Drop nedeniyle bozulan ayna eslesmeleri icin karsilik satirda kontrollu telafi ply ekleyin.",
        ],
        "Balance": [
            "+45/-45 sayilarini panel bazinda esitlenecek sekilde yeniden dagitin.",
            "Dengesiz kalan acilari merkez yerine dis bolgelere dagitmak yerine once sayisal dengeyi kurun.",
            "Yeni eklenen veya silinen her +45 icin karsilik -45 etkisini ayni panelde planlayin.",
        ],
        "OrientationPercentage": [
            "Asiri yuksek grup oranini dusurmek icin baska aci gruplarindan destekleyici ply yerlestirin.",
            "Asiri dusuk grup oranini, ayni panelde kontrollu eklemelerle alt sinira yaklastirin.",
            "Oran duzeltmesini tek bolgede toplamak yerine kalinlik boyunca yayin.",
        ],
        "ExternalPlies": [
            "Yuzeydeki ilk iki ply'yi +45/-45 ailesine cekin ve ters aci cifti olusturun.",
            "Ust ve alt yuzeyde ayni aci tekrarini azaltarak hasar toleransini dengeleyin.",
            "Yuzey duzeltmesi sonrasi balance ve coupling metriklerini tekrar kontrol edin.",
        ],
        "RegularDistribution": [
            "Ayni aci ply'larini kalinlik boyunca daha duzenli araliklarla yeniden yerlestirin.",
            "Lokal yigin olusan bolgede plileri komsu bosluklara dagitarak sapmayi azaltin.",
            "Dagilim duzeltmesi yaparken max grouping limitini asmamaya dikkat edin.",
        ],
        "MaxGrouping": [
            "Uzun ard arda gruplari ara acilar ile bolerek run uzunlugunu limit altina indirin.",
            "Mutlak limit ustundeki her segmenti once parcalayin, sonra ince ayar yapin.",
            "Parcalama sonrasi regular distribution ve orientation oranlarini yeniden dengeleyin.",
        ],
        "BucklingPlacement": [
            "+/-45 ply'lari orta eksenden dis bolgelere kaydirin.",
            "Ayni panelde buckling icin kritik dis bolgelerde +45/-45 varligini arttirin.",
            "Yuzeye tasima islemi sonrasi simetriyi bozmadiginizi kontrol edin.",
        ],
        "LateralBending": [
            "90 ply'lari orta bolgeden dis bolgelere tasiyarak moment kolunu buyutun.",
            "Bir panelde 90 yogunlugu varsa, diger satirlara yayarak etkisini optimize edin.",
            "Bu duzeltme sirasinda orientation yuzde sinirlarini koruyun.",
        ],
        "Coupling": [
            "Ciftsiz +45 veya -45 ply'larin komsu satirina ters aci ekleyin.",
            "Ayni panelde ciftlenmeyen segmentleri onceleyip lokal coupling etkisini azaltin.",
            "Ciftleme duzeltmesini simetri ve grouping sinirlariyla birlikte optimize edin.",
        ],
        "InterlaminarDisorientation": [
            "0/90 dogrudan komsuluklarini araya gecis acisi koyarak kirin.",
            "45 dereceyi asan komsu gecisleri kademeli aci dizisi ile yumusatin.",
            "Riskli gecisleri once dis bolgelerde degil, kritik komsu katmanlarda azaltin.",
        ],
        "DropOffStrategy": [
            "Drop event'leri ayni pencerede yigmaktan kacinin; sinirlara daha duzenli dagitin.",
            "Ayna satir drop desenini simetrik/pairing uyumlu hale getirin.",
            "Valley davranisi zayifsa sinirlar arasi gecisleri daha kademeli tasarlayin.",
        ],
        "SurfaceDropProtection": [
            "Yuzey koruma satirlarindaki DROP'lari kaldirin veya daha ic satirlara tasiyin.",
            "Mid-plane koruma bolgesine gelen DROP'lari komsu uygun satirlara kaydirin.",
            "Drop kaydirma sonrasinda panel monotonic ve drop strategy metriklerini tekrar kontrol edin.",
        ],
        "PanelValidation": [
            "Panel kalinlik sirasini fiziksel beklenti ile uyumlu monotonic duzene alin.",
            "DROP aktiflik deseni soldan saga bozulan satirlari tek tek duzeltin.",
            "Satir aci tutarsizliklarini azaltmak icin panel bazli aci gecislerini esleyin.",
        ],
        "_default": [
            "Ihlal hucrelerini panel-satir bazinda onceliklendirip kademeli duzeltme uygulayin.",
            "Duzeltme sonrasi etkilesen kurallari birlikte yeniden degerlendirin.",
            "Her iterasyonda buyuk yapisal degisiklik yerine kontrollu mikro degisiklik yapin.",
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
                return f"Ilk kritik odak panel P{panel}, satir {row} civarindadir."
            return f"First focus area is around panel P{panel}, row {row}."
        if finding.panels:
            panel = int(finding.panels[0]) + 1
            if language == "tr":
                return f"Ilk odak panel P{panel} uzerindedir."
            return f"First focus area is on panel P{panel}."
    return None


def get_rule_guidance(rule_id: str, *, language: str) -> Dict[str, str]:
    lang = normalize_report_language(language)
    by_lang = _RULE_GUIDANCE.get(lang, _RULE_GUIDANCE["tr"])
    return dict(by_lang.get(rule_id, by_lang.get("_default", {})))


def build_rule_recommendations(evaluation: RuleEvaluation, *, language: str) -> List[str]:
    lang = normalize_report_language(language)
    findings = list(evaluation.findings)
    if not findings:
        return []

    by_lang = _RULE_RECOMMENDATIONS.get(lang, _RULE_RECOMMENDATIONS["tr"])
    base = list(by_lang.get(evaluation.rule_id, by_lang.get("_default", [])))

    critical_count = sum(1 for item in findings if str(item.severity).lower() == "critical")
    warn_count = sum(1 for item in findings if str(item.severity).lower() == "warning")
    info_count = sum(1 for item in findings if str(item.severity).lower() == "info")

    dynamic: List[str] = []
    if lang == "tr":
        dynamic.append(
            f"Bulgularin dagilimi: {critical_count} kritik, {warn_count} uyari, {info_count} bilgi. Once kritik ihlalleri kapatin."
        )
        location = _location_hint(evaluation, language=lang)
        if location:
            dynamic.append(location)
        if float(evaluation.score_0_100) < 70.0:
            dynamic.append("Bu kural skoru dusuk; lokal yamalar yerine panel bazli yeniden dagitim yaklasimi uygulayin.")
    else:
        dynamic.append(
            f"Finding distribution: {critical_count} critical, {warn_count} warning, {info_count} info. Close critical items first."
        )
        location = _location_hint(evaluation, language=lang)
        if location:
            dynamic.append(location)
        if float(evaluation.score_0_100) < 70.0:
            dynamic.append("Rule score is low; prefer panel-level redistribution over tiny local patches.")

    out = dynamic + base
    return out[:6]


__all__ = [
    "build_rule_recommendations",
    "get_rule_guidance",
]
