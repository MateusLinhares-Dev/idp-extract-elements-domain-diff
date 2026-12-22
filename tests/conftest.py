import os
from pathlib import Path

import pytest

os.environ.update(
    {
        "AUTH_SECRET": "teste-" + "x" * 40,
        "AUTH_ADMIN_SECRET": "admin-" + "y" * 40,
        "REDIS_URL": os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15"),
        "JOB_QUEUE": "background",
        "SE_DRY_RUN": "true",
    }
)

SAMPLE_SGS = next(Path(__file__).resolve().parent.parent.joinpath("samples").glob("*SGS*.pdf"), None)


@pytest.fixture
def sample_sgs() -> Path:
    if SAMPLE_SGS is None:
        pytest.skip("coloque um PDF SGS em samples/ (pasta fora do git)")
    return SAMPLE_SGS
