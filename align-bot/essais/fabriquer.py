"""Scripts d'essai : la page « ALIGN ESSAIS » d'Adel (1er janvier 2027, 17 h 41). Copie des TABLEAU installes, plus la liste de chaque contact avec un
niveau de retest quand « Rejouer les derniers jours » est allume. Jamais poses sur les trois pages d'Adel, jamais d'alerte."""
from pathlib import Path

ICI = Path(__file__).parent


def essai(marche):
    s = (ICI.parent / "pine" / "trois" / f"TABLEAU_{marche}.pine").read_text(encoding="utf-8")

    def r(a, b):
        nonlocal s
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)

    r(f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"', 'indicator("ALIGN ESSAIS", shorttitle="ALIGN ESSAIS"')
    r("                teT := time\n", '''                teT := time
                if joursMesure > 0
                    string vg = ","
                    string li = "\\nC" + str.format_time(time, "ddMMHHmm", "Europe/Paris")
                    for v in array.from(scS, scP, scB, scH, atr15, d240, scU, etat.rsi1, rsi3, rsi5, rsi15)
                        li += vg + str.tostring(v, "#.##")
                    teJ += li
''')
    # la place : le plan du scenario n'est pas dessine dans la page d'essai quand on mesure
    return s


if __name__ == "__main__":
    for m in ("BTC", "GOLD", "DOLLAR"):
        (ICI / f"ESSAI_{m}.pine").write_text(essai(m), encoding="utf-8")
