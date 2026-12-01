from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from tempfile import mkdtemp
from uuid import uuid4

from agent_smith.data import TESTBED


class ContainerError(Exception):
    pass


class Container:
    """A SWE-bench container whose /testbed is a host folder.

    - with Container(image) as c: the container runs, the repo is in
      c.testbed on the host (the TESTBED_PATH for the file tools).
    - On exit, the container is removed, even after an exception.
    """

    def __init__(self, image: str) -> None:
        self.image = image
        self.name = f"agent_smith_{uuid4().hex[:8]}"  # unique per run
        self.workdir = Path(mkdtemp(prefix="agent_smith_"))
        self.testbed = self.workdir / "testbed"

    def __enter__(self) -> Container:
        # copy /testbed out of the image, then mount it back: the file
        # tools work on the host folder, the tests run in the container
        copy = self._docker("create", self.image).strip()
        self._docker("cp", f"{copy}:{TESTBED}", str(self.testbed))
        self._docker("rm", copy)
        self._docker(
            "run", "-d", "--name", self.name,
            "-v", f"{self.testbed}:{TESTBED}:z",  # z: SELinux relabel
            self.image, "sleep", "infinity",  # keeps it alive for exec
        )
        return self

    def __exit__(self, *exc: object) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
        # files written as root by the tests can't be removed: skip them
        shutil.rmtree(self.workdir, ignore_errors=True)

    def _docker(self, *args: str) -> str:
        """Run one docker command; raise ContainerError if it fails."""

        result = subprocess.run(
            ["docker", *args], capture_output=True, text=True
        )
        if result.returncode != 0:
            raise ContainerError(result.stderr.strip())
        return result.stdout
