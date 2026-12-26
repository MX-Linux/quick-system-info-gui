"""Check the PolicyKit paths after a packager overrides the install prefix."""

import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def test_install(cmake, build, config):
    prefix = "/opt/Quick System Info"
    with tempfile.TemporaryDirectory() as stage:
        command = [cmake, "--install", build, "--prefix", prefix]
        if config:
            command.extend(["--config", config])
        # The install script also writes two files outside DESTDIR. Keep any
        # existing install manifest and policy from the developer's last build.
        generated = [Path(build) / name for name in (
            "install_manifest.txt", "org.mxlinux.quick-system-info-gui.policy"
        )]
        previous = {path: path.read_bytes() if path.exists() else None for path in generated}
        try:
            subprocess.run(command, env=dict(os.environ, DESTDIR=stage), check=True)
        finally:
            for path, contents in previous.items():
                if contents is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(contents)

        root = Path(stage + prefix)
        policy = ET.parse(root / "share/polkit-1/actions/org.mxlinux.quick-system-info-gui.policy")
        for suffix in ("", "-list"):
            action = "org.mxlinux.quick-system-info-gui" + suffix
            helper = "lib/quick-system-info-gui/qsig-lib" + suffix
            installed = root / helper
            if not installed.is_file() or not (installed.stat().st_mode & stat.S_IXOTH):
                raise RuntimeError(f"Missing executable helper {installed}")

            paths = policy.findall(f"./action[@id='{action}']/annotate[@key='org.freedesktop.policykit.exec.path']")
            actual = [entry.text for entry in paths]
            # PolicyKit sees the final installation, without the packaging stage.
            if actual != [f"{prefix}/{helper}"]:
                raise RuntimeError(f"{action} points to {actual}, expected {prefix}/{helper}")


if __name__ == "__main__":
    test_install(*sys.argv[1:])
