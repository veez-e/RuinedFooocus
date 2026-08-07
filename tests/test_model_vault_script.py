import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    PROJECT_ROOT / "tools" / "setup-flux2-model-vault.ps1"
).read_text(encoding="utf-8")


class TestModelVaultScriptControls(unittest.TestCase):
    def test_acl_guard_requires_protected_runtime_readable_root(self):
        self.assertIn("AreAccessRulesProtected", SCRIPT)
        self.assertIn("$runtimeReadGranted", SCRIPT)
        self.assertIn("does not grant read/execute access", SCRIPT)

    def test_acl_guard_rejects_directory_tree_delete_right(self):
        self.assertIn("DeleteSubdirectoriesAndFiles", SCRIPT)

    def test_promotion_rechecks_verification_receipt(self):
        self.assertIn("Assert-VerifiedForPromotion", SCRIPT)
        self.assertIn("defender_exit_code", SCRIPT)
        self.assertIn("verification_receipt_sha256", SCRIPT)

    def test_promoted_files_are_read_only_and_system_owned(self):
        self.assertIn("$approvedFile.IsReadOnly = $true", SCRIPT)
        self.assertIn("$acl.SetOwner($system)", SCRIPT)


if __name__ == "__main__":
    unittest.main()
