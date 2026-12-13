"""RE10041 (13/12) : request.security() renvoie un objet na sur les premières bougies → chaque objet MTF doit être remplacé par un objet vide avant lecture de ses champs."""
import os, re, unittest

PINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_MTF_PRO_v25.pine")


class ObjetsNa(unittest.TestCase):
    def test_chaque_objet_request_security_est_protege(self):
        src = open(PINE, encoding="utf-8").read()
        objets = re.findall(r"^\s*([A-Z]\w+) (\w+) = request\.security\(", src, re.M)
        self.assertGreaterEqual(len(objets), 5)
        for typ, nom in objets:
            self.assertRegex(src, rf"if na\({nom}\)\n\s+{nom} := {typ}\.new\(\)", f"{nom} non protégé")


if __name__ == "__main__":
    unittest.main()
