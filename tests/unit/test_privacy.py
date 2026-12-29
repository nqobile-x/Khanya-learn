"""Taking personal details out, without wrecking ordinary code. Every value here is made up."""

import pytest

from khanya.privacy import redact


@pytest.mark.parametrize(
    "private",
    [
        "thandi@example.co.za",
        "082 555 0142",
        "+27 82 555 0142",
        "0825550142",
        "9001015009087",
        "900101 5009 08 7",
        "4111 1111 1111 1111",
        "gsk_abcdefghijklmnop1234",
        "sk-proj-abcdefgh12345678",
        "ghp_abcdefghijklmnop1234",
        "AKIAABCDEFGHIJKLMNOP",  # gitleaks:allow - made up
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.c2lnbmF0dXJl",  # gitleaks:allow - made up
    ],
)
def test_private_values_are_removed(private):
    assert private not in redact(f"x = 1  # {private}\n")


def test_secrets_in_code_are_removed_and_the_code_still_reads():
    assert redact("db_password = 'correct-horse'") == "db_password = '[secret removed]'"
    assert "s3cret" not in redact("url = 'postgresql://app:s3cret@db/khanya'")
    assert "MIIB" not in redact("-----BEGIN RSA PRIVATE KEY-----\nMIIBabc\n-----END RSA PRIVATE KEY-----")


@pytest.mark.parametrize(
    "code",
    [
        "for i in range(1000000):\n    total += i\n",
        '@GetMapping("/{id}")',
        "numbers = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]",
        "pi = 3.141592653589793",
        "@Autowired\nprivate Repo repo;",
        "token = get_token()",
        "date = '2027-01-20'",
    ],
)
def test_ordinary_code_is_left_alone(code):
    assert redact(code) == code


def test_long_hostile_text_is_quick():
    import time

    began = time.perf_counter()
    for piece in ("a", "1 ", "a@", "password", "-----BEGIN A-----", "https://a:", "eyJ", "a."):
        redact((piece * 10_000)[:10_000])
    assert time.perf_counter() - began < 2


@pytest.mark.parametrize("number", ["9001015009087", "082 555 0142", "4111 1111 1111 1111"])
@pytest.mark.parametrize("ending", [".", ". Is that ok?", ",", "", ")"])
def test_a_number_at_the_end_of_a_sentence_is_still_removed(number, ending):
    assert "removed]" in redact(f"It is {number}{ending}")


def test_long_decimals_in_code_are_left_alone():
    assert redact("x = 3.1415926535897 + 1234567890123.5") == "x = 3.1415926535897 + 1234567890123.5"
