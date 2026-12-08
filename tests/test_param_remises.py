import unittest

from utils.param_remises import ParamRemiseErreur, _valider_param_remise


class ValidationParamRemiseTests(unittest.TestCase):
    def test_valide_les_champs_optionnels_et_conserve_leur_texte(self):
        resultat = _valider_param_remise(
            12, "  Remise famille  ", "  règle  ", " formule\ntexte ", True, "3"
        )

        self.assertEqual(
            resultat,
            (12, "Remise famille", "  règle  ", " formule\ntexte ", True, 3),
        )

    def test_autorise_priorite_et_champs_absents(self):
        resultat = _valider_param_remise(1, "Remise", None, None, False, None)

        self.assertEqual(resultat, (1, "Remise", None, None, False, None))

    def test_refuse_nom_vide(self):
        with self.assertRaises(ParamRemiseErreur):
            _valider_param_remise(1, "  ", "règle", "formule", True, None)

    def test_refuse_saison_absente_ou_invalide(self):
        for id_saison in (None, 0, "1.5", "invalide"):
            with self.subTest(id_saison=id_saison):
                with self.assertRaises(ParamRemiseErreur):
                    _valider_param_remise(
                        id_saison, "Remise", "règle", "formule", True, None
                    )

    def test_refuse_priorite_non_entiere(self):
        with self.assertRaises(ParamRemiseErreur):
            _valider_param_remise(1, "Remise", "règle", "formule", True, "1.5")

    def test_refuse_priorite_hors_limite_postgresql(self):
        with self.assertRaises(ParamRemiseErreur):
            _valider_param_remise(
                1, "Remise", "règle", "formule", True, "2147483648"
            )

    def test_refuse_etat_actif_non_booleen(self):
        with self.assertRaises(ParamRemiseErreur):
            _valider_param_remise(1, "Remise", "règle", "formule", 1, None)


if __name__ == "__main__":
    unittest.main()