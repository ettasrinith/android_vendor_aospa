#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the setup and restore packages before releasing an OTA."""
import sys
from zipfile import ZipFile


def check(entries, flavor):
    paths = {path.removeprefix("SYSTEM_EXT/").removeprefix("SYSTEM/system_ext/")
             for path in entries if path.startswith(("SYSTEM_EXT/", "SYSTEM/system_ext/"))}
    product = {path.removeprefix("PRODUCT/").removeprefix("SYSTEM/product/")
               for path in entries if path.startswith(("PRODUCT/", "SYSTEM/product/"))}
    obsolete = (
        "priv-app/Seedvault/", "priv-app/ArcvelleSeedvault/", "app/LocalContactsBackup/",
        "etc/sysconfig/allowlist_com.stevesoltys.seedvault.xml",
        "etc/permissions/permissions_com.stevesoltys.seedvault.xml",
        "etc/default-permissions/default-permissions_com.stevesoltys.seedvault.xml",
        "etc/default-permissions/default-permissions_org.calyxos.backup.contacts.xml",
    )
    if (any(p.startswith(obsolete) for p in paths)
            or "overlay/ArcvelleSeedvaultOverlay.apk" in product):
        raise SystemExit("Stale backup components in target files")
    wizards = {
        flavor_: {f"priv-app/{name}/{name}.apk", f"etc/permissions/{name}.xml"}
        for flavor_, name in (("vanilla", "ArcvelleSetupWizard"), ("gapps", "ArcvelleSetupWizardGms"))
    }
    local_backup = {
        "priv-app/AppDataBackup/AppDataBackup.apk",
        "etc/permissions/privapp-permissions-appbackup.xml",
    }
    expected = set(wizards.get(flavor, ()))
    if flavor in ("vanilla", "gapps"):
        expected.update(local_backup)
    invalid = expected ^ (paths & set().union(local_backup, *wizards.values()))
    if invalid:
        raise SystemExit(f"Wrong {flavor} setup or backup files: " + ", ".join(sorted(invalid)))
    if flavor != "gapps" and any(p.startswith(("priv-app/SetupWizard/",
                                               "priv-app/SetupWizardPixelPrebuilt_versioned/"))
                                 for p in paths):
        raise SystemExit(f"Unexpected Google Setup Wizard in {flavor} target files")


if __name__ == "__main__":
    with ZipFile(sys.argv[1]) as archive:
        check(archive.namelist(), sys.argv[2])
