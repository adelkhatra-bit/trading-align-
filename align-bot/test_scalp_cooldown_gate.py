"""Porte unique du cooldown scalp : un signal routé bloque tout nouveau signal scalp (LONG ou SHORT) pendant le cooldown."""
import align_bot


def test_pas_de_signal_pendant_cooldown_quel_que_soit_le_sens():
    now = 1_000_000.0
    mem = {"last_signal_at": now - 5, "last_signal_key": "1:111"}
    assert align_bot.scalp_cooldown_actif(mem, now=now) is True


def test_signal_autorise_apres_cooldown():
    now = 1_000_000.0
    mem = {"last_signal_at": now - align_bot.SCALP_AUTO_SIGNAL_COOLDOWN_S - 1}
    assert align_bot.scalp_cooldown_actif(mem, now=now) is False


def test_memoire_vide_ne_bloque_pas():
    assert align_bot.scalp_cooldown_actif({}, now=1_000_000.0) is False
    assert align_bot.scalp_cooldown_actif(None, now=1_000_000.0) is False


def test_valeur_invalide_ne_bloque_pas():
    assert align_bot.scalp_cooldown_actif({"last_signal_at": "n/a"}, now=1_000_000.0) is False
