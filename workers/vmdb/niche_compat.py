"""Conservative title-anchored niche compatibility for neural research retrieval.
Embedding similarity is only computed/ranked inside compatible niches.
Unknown categories/niches are held; this is not SKU, seller or demand proof.
"""
import re
import unicodedata

def normalized(text):
    text=unicodedata.normalize("NFKD",str(text or "")).casefold()
    return " ".join(re.sub(r"[^\w]+"," ","".join(c for c in text if not unicodedata.combining(c))).split())

# Curated device-level anchors for the currently enabled VMDB niche taxonomy.
# Extend with reviewed regression examples before enabling additional niches.
PATTERNS={
 "acoustic_diagnostics":r"\bacoustic (?:imaging|camera|imager)|\bultrasonic (?:leak detector|leak detection|imaging|camera)|ακουστικ\w* (?:καμερ|απεικον|διαγνωσ)",
 "airbnb_access":r"\b(?:smart|digital|electronic|keypad|fingerprint) (?:door )?lock\b|εξυπν\w* κλειδαρι|ηλεκτρονικ\w* κλειδαρι",
 "airbnb_energy":r"\b(?:smart|wifi|wi fi|programmable) thermostat\b|\bhvac (?:controller|control system)|θερμοστατ\w*|ελεγκτ\w* κλιματισ",
 "backup_power":r"\b(?:portable power station|solar generator|uninterruptible power supply|ups battery backup|battery power station)\b|σταθμ\w* ενεργει|αδιαλειπτ\w* τροφοδοσ",
 "electric_hydrofoil":r"\b(?:efoil|e foil|electric hydrofoil|electric foil board)\b|ηλεκτρικ\w* hydrofoil",
 "ev_diagnostics":r"\b(?:ev|electric vehicle|hybrid vehicle|high voltage battery) (?:diagnostic|battery tester|scan tool|scanner|diagnostics)|διαγνωστικ\w* ηλεκτρικ\w* οχημα",
 "freeze_drying":r"\b(?:freeze dryer|freeze drying machine|lyophilizer|lyophiliser)\b|λυοφιλιωτ|μηχαν\w* λυοφιλιωσ",
 "golf_launch":r"\bgolf (?:launch monitor|simulator|swing analyzer|swing analyser)|launch monitor|προσομοιωτ\w* γκολφ",
 "humidity":r"\b(?:dehumidifier|air quality monitor|air purifier)\b|αφυγραντ|μετρητ\w* ποιοτητ\w* αερ|καθαριστ\w* αερ",
 "motion_simulation":r"\b(?:motion simulator|motion platform|motion cockpit|motion racing simulator|6dof simulator)\b|προσομοιωτ\w* κινησ",
 "pipe_inspection":r"\b(?:pipe|sewer|drain|pipeline) (?:inspection camera|camera|inspection system|inspection robot|endoscope)|καμερ\w* (?:σωλην|αποχετευ)",
 "portable_3d_scanning":r"\b(?:3d scanner|3d scanning system|3d laser scanner|3d optical scanner|structured light scanner|3d scanning device)\b|τρισδιαστατ\w* σαρωτ|σαρωτ\w* 3d",
 "precision_concrete":r"\b(?:rebar detector|rebar scanner|concrete scanner|concrete cover meter|rebar locator|covermeter)\b|ανιχνευτ\w* οπλισμ|σαρωτ\w* σκυροδεμ",
 "precision_survey":r"\b(?:rtk|gnss|total station|surveying receiver|gps survey receiver)\b|τοπογραφ\w* (?:δεκτ|σταθμ|εξοπλισμ)",
 "premium_3d_printing":r"\b(?:3d printer|3d printing machine|fdm printer|resin printer)\b|εκτυπωτ\w* 3d|τρισδιαστατ\w* εκτυπωτ",
 "premium_espresso":r"\b(?:espresso machine|espresso maker|coffee espresso machine|coffee machine)\b|μηχαν\w* (?:espresso|εσπρεσο|καφε)",
 "smart_astronomy":r"\b(?:smart telescope|astronomical telescope|telescope|astrophotography system|astrophotography camera)\b|τηλεσκοπ|αστροφωτογραφικ\w* καμερ",
 "smart_embroidery":r"\b(?:embroidery machine|digital embroidery machine|multi needle embroidery)\b|κεντητικ\w* μηχαν",
 "thermal_inspection":r"\b(?:thermal imag(?:er|ing|ery)|thermal camera|infrared (?:thermal )?camera|thermographic camera)\b|θερμοκαμερ|θερμογραφικ\w* καμερ",
 "underwater_inspection":r"\b(?:underwater (?:inspection|camera|drone|rov)|subsea (?:camera|inspection)|remotely operated underwater vehicle)\b|υποβρυχι\w* (?:καμερ|επιθεωρη|οχημα)",
}
COMPILED={k:re.compile(v) for k,v in PATTERNS.items()}
ACCESSORY=re.compile(r"^(?:(?:replacement|spare|protective) )?(?:case|cover|bag|strap|cable|charger|battery|lens cap|adapter|mount|stand|tripod|filter|accessory|accessories)\b|\b(?:case|cover|bag|strap|cable|charger|battery|lens cap|adapter|mount|stand|tripod|filter|accessories) (?:for|compatible with)\b|^(?:θηκη|καλωδιο|μπαταρια|βαση|ανταλλακτικο)\b")

def compatible_niches(title, category=None):
    """Title anchors mandatory; category is not proof of product identity."""
    text=normalized(title)
    if not text or ACCESSORY.search(text):
        return frozenset()
    return frozenset(key for key,pattern in COMPILED.items() if pattern.search(text))
