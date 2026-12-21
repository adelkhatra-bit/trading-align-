"""Garde-fou : les zones structurelles 1 h / 4 h dessinées sur l'or sont VISUELLES SEULEMENT.

Le bloc ajouté en fin de ALIGN_MTF_PRO_v25.pine ne doit jamais écrire ni lire une
variable du plan (Entry, SL, TP, zone, décision) ni modifier le bridge. Il doit être
réservé à l'or (isGold) et piloté par le réglage voirZonesStruct.
"""

from pathlib import Path
import re

PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v25.pine"
MARKER = "Or : zones structurelles 1 h / 4 h dessinées (VISUEL SEUL)"


def _source() -> str:
    return PINE.read_text(encoding="utf-8")


def _block() -> str:
    src = _source()
    assert MARKER in src, "bloc visuel des zones structurelles absent"
    return src.split(MARKER, 1)[1]


def test_input_declared_in_affichage_group():
    src = _source()
    assert re.search(
        r'voirZonesStruct\s*=\s*input\.bool\(true,\s*"[^"]*visuel seul[^"]*",\s*group=grpA\)',
        src,
    ), "réglage voirZonesStruct manquant ou mal placé"


def test_block_is_gated_to_gold_and_toggle():
    block = _block()
    assert "if voirZonesStruct and isGold" in block


def test_block_assigns_no_plan_or_bridge_state():
    block = _block()
    # Aucune affectation de variable dans le bloc visuel (seulement des dessins).
    assert ":=" not in block, "le bloc visuel ne doit rien affecter"
    # Aucune lecture des variables de plan ou de décision.
    forbidden = [
        "entC", "slC", "tp1C", "tp2C", "tp1M", "tp2M", "entM", "slM",
        "zBasC", "zHautC", "zBasM", "zHautM", "zBas", "zHaut",
        "planFigeOn", "planAffUi", "planPendingUi", "bridgePayload", "alert(",
    ]
    for name in forbidden:
        assert not re.search(r"\b" + re.escape(name) + r"\b", block), f"lecture interdite : {name}"


def test_bridge_alert_unchanged_and_before_block():
    src = _source()
    assert src.count("alert(bridgePayload, alert.freq_all)") == 1
    assert src.index("alert(bridgePayload, alert.freq_all)") < src.index(MARKER)


def test_suppression_des_boites_gardee_si_tableau_vide():
    """Régression RE10045 : Pine exécute `for i = 0 to -1` une fois (i = 0) quand le
    tableau est vide, donc array.get(…, 0) plante. La boucle doit être gardée par
    `array.size(zStructBoxes) > 0`."""
    block = _block()
    garde = "if array.size(zStructBoxes) > 0"
    assert garde in block, "garde de taille absente avant la suppression des boîtes"
    apres_garde = block.split(garde, 1)[1]
    assert "for zI = 0 to array.size(zStructBoxes) - 1" in apres_garde.split("array.clear(zStructBoxes)", 1)[0]
    assert block.index(garde) < block.index("for zI = 0 to array.size(zStructBoxes) - 1")
