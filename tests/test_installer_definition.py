import unittest
from pathlib import Path


class InstallerDefinitionTests(unittest.TestCase):
    def test_inno_setup_installs_all_application_files_and_shortcuts(self):
        script = Path("packaging/AuditoriaMagazan.iss").read_text(encoding="utf-8")
        self.assertIn('AppPublisher={#AppPublisher}', script)
        self.assertIn('PrivilegesRequired=lowest', script)
        self.assertIn('recursesubdirs createallsubdirs', script)
        self.assertIn('Name: "{autoprograms}\\Auditoria Magazan"', script)
        self.assertIn('Name: "{autodesktop}\\Auditoria Magazan"', script)
        self.assertIn('UninstallDisplayIcon={app}\\{#AppExeName}', script)

    def test_installer_does_not_delete_user_application_data(self):
        script = Path("packaging/AuditoriaMagazan.iss").read_text(encoding="utf-8")
        self.assertNotIn("[UninstallDelete]", script)
        self.assertNotIn(".auditoria_magazan", script)


if __name__ == "__main__":
    unittest.main()
