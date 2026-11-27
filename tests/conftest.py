import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common import tokens  # noqa: E402


@pytest.fixture(autouse=True, scope="session")
def no_network_token_counts():
    """Tests never call any API, not even the free count_tokens endpoint."""
    tokens.force_estimate()
