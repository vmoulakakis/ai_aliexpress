import unittest
from workers.vmdb.niche_compat import compatible_niches

class NicheCompatibility(unittest.TestCase):
    def assert_only(self,title,niche):
        self.assertEqual(compatible_niches(title),frozenset([niche]))
    def test_acoustic(self): self.assert_only("FOTRIC Sonic3 Acoustic Imaging Camera for Electrical Partial Discharge", "acoustic_diagnostics")
    def test_astronomy(self): self.assert_only("Seestar S50 Pro All-in-One Smart Astronomical Telescope APO Optics", "smart_astronomy")
    def test_thermal(self): self.assert_only("NOYAFA NF-521 Basic Industrial Thermal Imager", "thermal_inspection")
    def test_survey(self): self.assert_only("Hi Target V90 Cheap Gnss Price Differential Receiver Gps Rtk", "precision_survey")
    def test_survey_other(self): self.assert_only("Sino Comnav N3 T300 Mars Laser A10Plus Gnss Receiver Surveying Equipment Rtk Gps", "precision_survey")
    def test_jacket(self): self.assertFalse(compatible_niches("Μεσάτο σακάκι με κουμπί και καρό μοτίβο - Πούρο"))
    def test_dress(self): self.assertFalse(compatible_niches("Φόρεμα Desigual Sirsal 23SWVW33-2000 Γυναικείο"))
    def test_shoes(self): self.assertFalse(compatible_niches("Sneaker Saucony Originals Progrid Triumph 4"))
    def test_watch(self): self.assertFalse(compatible_niches("Thorton KLOK 9402311 Smartwatch 45mm"))
    def test_3d(self): self.assert_only("Portable 3D Scanner for Reverse Engineering", "portable_3d_scanning")
    def test_greek(self): self.assert_only("Φορητός τρισδιάστατος σαρωτής υψηλής ακρίβειας", "portable_3d_scanning")
    def test_accessory(self): self.assertFalse(compatible_niches("Protective case for smart telescope"))
    def test_category_not_enough(self): self.assertFalse(compatible_niches("Premium item", "3d scanner"))
    def test_unknown(self): self.assertFalse(compatible_niches(None))
    def test_print_not_scan(self): self.assert_only("Premium multicolor 3D Printer", "premium_3d_printing")
if __name__=="__main__": unittest.main()
