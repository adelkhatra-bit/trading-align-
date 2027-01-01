import sys; sys.path.insert(0,'.')
from test_script_taille import mots
from pathlib import Path
M='''
var map<string, int> mes = map.new<string, int>()
f_m(string k, bool g) =>
    map.put(mes, k + (g ? " G" : " P"), nz(map.get(mes, k + (g ? " G" : " P"))) + 1)
f_essai(int s, float niv, string nom) =>
    var float e = na
    var float at = na
    var string k1 = ""
    var string k2 = ""
    var string k3 = ""
    var string k4 = ""
    if barstate.isconfirmed and bonneUT and not na(atr15)
        if not na(e)
            bool perdu = (s == 1 ? e - low : high - e) >= 0.5 * at
            bool gagne = (s == 1 ? high - e : e - low) >= at
            if perdu or gagne
                f_m(k1, not perdu)
                f_m(k2, not perdu)
                f_m(k3, not perdu)
                f_m(k4, not perdu)
                e := na
        else if s == 1 ? low <= niv + 0.05 * atr15 : high >= niv - 0.05 * atr15
            e := niv
            at := atr15
            float ch = (150 - etat.rsi1 - rsi3 - rsi5) / 3 * s
            k1 := "RSI135 " + (ch < 5 ? "a<5" : ch < 10 ? "b<10" : ch < 15 ? "c<15" : ch < 20 ? "d<20" : "e>20")
            k2 := "NOM " + str.replace(nom, s == 1 ? "support" : "resistance", "solide")
            k3 := "H4 " + (nz(d240) == s ? "pour" : nz(d240) == -s ? "contre" : "neutre") + (ch >= 15 ? " chaud" : " froid")
            k4 := "TOUT"
f_essai(1, rtL[1], rlN[1])
f_essai(-1, rtS[1], rsN[1])
if barstate.islast
    string z = "MESURE depuis " + str.format_time(chart.left_visible_bar_time, "dd/MM") + " n" + str.tostring(bar_index)
    ks = map.keys(mes)
    array.sort(ks)
    for k in ks
        z += "|" + k + "=" + str.tostring(map.get(mes, k))
    label.new(bar_index, high, z)
'''
for m in ('BTC','GOLD'):
    s=Path(f'pine/trois/TABLEAU_{m}.pine').read_text(encoding='utf-8')
    # version de mesure : sans les commentaires de position ni les dessins, pour tenir dans la limite ; jamais publiee
    i=s.index('        else if barstate.isconfirmed and envoiSuivi > 0'); j=s.index('\n\n',i) if '\n\n' in s[i:i+2500] else None
    k=s.index('            f_info(tCom,',i); k=s.index('\n',k)+1
    s=s[:i]+s[k:]
    a=s.index('    if voirMilieu and solide'); b=s.index('    f_trou(fvgSousBas',a); s=s[:a]+s[b:]
    a=s.index('if barstate.islast and bonneUT and voirScen'); b=s.index('// Alerte et Telegram : un scenario',a) if '// Alerte et Telegram : un scenario' in s else None
    s=s+M
    Path(f'/tmp/mesure_{m}.pine').write_text(s,encoding='utf-8'); print(m,mots(s))
