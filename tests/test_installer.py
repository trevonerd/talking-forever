"""Run with python -m unittest discover -s tests -p test_installer.py -v.

For the Windows integration tests, put Inno Setup 7's ISCC.exe on PATH or set
ISCC to its full path. Use a standard account and an NTFS temp directory.

Manual check with the full setup on a clean Windows profile:
1. Verify the default per-user installation works without a UAC prompt.
2. On a fresh profile, select a restricted parent on a second drive and
   click Next. Check that the wizard stays on the directory page.
3. Choose a writable folder on that same drive and finish installation.
   Check the Start shortcut, optional Balanced model and uninstall.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = (Path(__file__).resolve().parents[1] / "installer" / "companion.iss").read_text("utf-8-sig")
ISCC = os.environ.get("ISCC") or shutil.which("ISCC.exe")


def section(name):
    return SCRIPT.split(f"[{name}]\n", 1)[1].split("\n[", 1)[0]


class InstallerPolicy(unittest.TestCase):
    def test_per_user_default(self):
        setup = section("Setup").splitlines()
        self.assertIn("PrivilegesRequired=lowest", setup)
        self.assertIn(r"DefaultDirName={localappdata}\Programs\Talking Forever Alpha", setup)
        self.assertFalse(any(line.startswith("PrivilegesRequiredOverridesAllowed=") for line in setup))

    def test_interactive_retry(self):
        click = section("Code").split("function NextButtonClick", 1)[1].split("\nend;", 1)[0]
        self.assertIn("CurPageID = wpSelectDir", click)
        self.assertIn("not WizardSilent", click)
        self.assertIn("Problem := DestinationError", click)
        self.assertIn("Result := False", click)
        self.assertIn("DestinationDenied=", section("CustomMessages"))


def fixture():
    # Compile the real Pascal code with a single marker file. No companion,
    # registry writes, shortcuts, uninstaller or model downloads.
    return r"""
#define BaseName "unused.bin"
#define BaseHash "unused"
[Setup]
AppName=Destination test
AppVersion=1
DefaultDirName={localappdata}\DestinationTest
PrivilegesRequired=lowest
UsePreviousAppDir=no
Uninstallable=no
DirExistsWarning=no
OutputDir=.
OutputBaseFilename=probe
[Files]
Source: "marker.txt"; DestDir: "{app}"
""" + "".join(f"[{name}]\n{section(name)}\n" for name in ("Languages", "CustomMessages", "Code"))


@unittest.skipUnless(os.name == "nt" and ISCC, "Requires Windows and Inno Setup 7")
class DestinationAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        (cls.root / "marker.txt").write_text("ok", encoding="ascii")
        (cls.root / "probe.iss").write_text(fixture(), encoding="utf-8-sig")
        subprocess.run([ISCC, "/Q", "probe.iss"], cwd=cls.root, check=True, timeout=90)

    def setUp(self):
        self.base = self.root / self._testMethodName
        self.base.mkdir()

    def install(self, dest, expected):
        process = subprocess.run(
            [self.root / "probe.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES",
             "/NORESTART", "/LANG=en", f"/DIR={dest}"],
            cwd=self.root, timeout=60,
        )
        self.assertEqual(process.returncode, expected)
        self.assertEqual((dest / "marker.txt").exists(), expected == 0)

    def deny(self, folder, right):
        # Only disposable directories. No inheritance or drive-wide ACL changes.
        folder.mkdir(parents=True)
        subprocess.run(["icacls", folder, "/deny", f"*S-1-1-0:({right})"], check=True)

    def test_writable_program_files_and_reinstall(self):
        dest = self.base / "Program Files" / "Talking Forever"
        self.install(dest, 0)
        self.install(dest, 0)

    def test_denied_parent_then_writable_sibling(self):
        denied = self.base / "Program Files"
        self.deny(denied, "AD")  # Add subdirectory
        with self.assertRaises(PermissionError):
            (denied / "control").mkdir()
        self.install(denied / "Talking Forever", 7)  # PrepareToInstall stopped Setup
        self.assertEqual(list(denied.iterdir()), [])
        self.install(self.base / "Apps" / "Talking Forever", 0)

    def test_denied_ancestor_with_missing_intermediate_folder(self):
        denied = self.base / "Games"
        self.deny(denied, "AD")
        self.install(denied / "Apps" / "Talking Forever", 7)
        self.assertEqual(list(denied.iterdir()), [])

    def test_existing_destination_denies_new_folders(self):
        dest = self.base / "Talking Forever"
        self.deny(dest, "AD")
        self.install(dest, 7)

    def test_existing_destination_denies_new_files(self):
        dest = self.base / "Talking Forever"
        self.deny(dest, "WD")  # Add file
        with self.assertRaises(PermissionError):
            (dest / "control.txt").touch()
        self.install(dest, 7)
        self.assertEqual(list(dest.iterdir()), [])
