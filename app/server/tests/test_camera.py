import os
from pathlib import Path

import pytest
import varlink
from conftest import StartService

from radium226.jean_loup.app.common.varlink import connect, error_name


@pytest.mark.parametrize(
    ("script", "expected_error"),
    [
        ('while [[ "${1}" != "--output" ]]; do shift; done; echo "picture" >"${2}"', None),
        ('echo "ERROR: *** no cameras available ***" >&2; exit 255', "NoCamera"),
        ('echo "The camera is broken" >&2; exit 1', "CameraFailed"),
    ],
)
def test_pictures_are_taken_by_rpicam_still(
    tmp_path: Path, start_service: StartService, script: str, expected_error: str | None
) -> None:
    program_path = tmp_path / "rpicam-still"
    program_path.write_text(f"#!/usr/bin/env bash\n{script}\n")
    program_path.chmod(0o755)
    start_service(
        "Camera",
        "radium226.jean_loup.app.camera",
        RUNTIME_DIRECTORY=tmp_path,
        PATH=f"{tmp_path}:{os.environ['PATH']}",
    )

    with connect("Camera", timeout=10) as camera:
        if expected_error is None:
            assert Path(camera.TakePicture()["path"]).read_text() == "picture\n"
        else:
            with pytest.raises(varlink.VarlinkError) as error:
                camera.TakePicture()
            assert error_name(error.value) == expected_error
