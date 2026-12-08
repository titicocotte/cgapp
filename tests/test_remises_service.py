import unittest
from decimal import Decimal

from utils.remises import RemiseErreur, _exiger_remise_manuelle, _valider_donnees


class ValidationRemiseTests(unittest.TestCase):
    def test_refuse_la_gestion_manuelle_d_une_remise_automatique(self):
        with self.assertRaises(RemiseErreur):
            _exiger_remise_manuelle("AUTOMATIQUE")

    def test_autorise_la_gestion_manuelle_d_une_remise_manuelle(self):
        _exiger_remise_manuelle("MANUELLE")

    def test_valide_montant_francais_et_champs_optionnels(self):
        resultat = _valider_donnees(
            1,
            2,
            None,
            None,
            "MANUELLE",
            "12,50",
            "  Remise exceptionnelle  ",
        )

        self.assertEqual(resultat[5], Decimal("12.50"))
        self.assertIsNone(resultat[2])
        self.assertIsNone(resultat[3])
        self.assertEqual(resultat[6], "Remise exceptionnelle")

    def test_rejette_identifiant_non_entier(self):
        with self.assertRaises(RemiseErreur):
            _valider_donnees(1.5, 2, None, None, "MANUELLE", "12.50", None)

    def test_rejette_montant_nul(self):
        with self.assertRaises(RemiseErreur):
            _valider_donnees(1, 2, None, None, "MANUELLE", "0", None)

    def test_rejette_type_non_autorise(self):
        with self.assertRaises(RemiseErreur):
            _valider_donnees(1, 2, None, None, "AUTRE", "12.50", None)

    def test_rejette_montant_hors_limite_postgresql(self):
        with self.assertRaises(RemiseErreur):
            _valider_donnees(1, 2, None, None, "AUTOMATIQUE", "100000000", None)


if __name__ == "__main__":
    unittest.main()