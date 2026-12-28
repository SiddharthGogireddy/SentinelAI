import pytest

from backend.services.sharing_negation import sharing_is_denied


@pytest.mark.parametrize("clause, denied", [
    ("We do not share your information with third parties.", True),
    ("We don\u2019t sell or rent your data. We will never disclose it.", True),
    ("We do not sell your data, but we share it with partners.", False),
    ("We do not sell your data. We share it with partners.", False),
    ("We do not share your data without your consent.", False),
    ("We do not share your data except as described below.", False),
    ("We share your data with partners.", False),
    ("Third-party advertisers may place cookies.", False),
])
def test_sharing_is_denied(clause, denied):
    assert sharing_is_denied(clause) == denied
