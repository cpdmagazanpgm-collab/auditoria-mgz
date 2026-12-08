import unittest

from scripts.write_version_info import generate_version_info


class VersionInfoTests(unittest.TestCase):
    def test_generates_company_product_and_version_metadata(self):
        result = generate_version_info("v1.2.3")
        self.assertIn("CompanyName', 'CPD Magazan", result)
        self.assertIn("ProductName', 'Auditoria Magazan", result)
        self.assertIn("FileVersion', '1.2.3", result)
        self.assertIn("filevers=(1, 2, 3, 0)", result)

    def test_accepts_four_part_versions(self):
        result = generate_version_info("2.4.6.8")
        self.assertIn("filevers=(2, 4, 6, 8)", result)

    def test_rejects_invalid_version(self):
        with self.assertRaises(ValueError):
            generate_version_info("versao-final")


if __name__ == "__main__":
    unittest.main()
