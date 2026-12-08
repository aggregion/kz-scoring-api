from kz_scoring_api.hashing import hash_phone, hash_phone_plus
from kz_scoring_api.lookup import resolve_phone_hash


def test_resolve_none_when_no_input():
    assert resolve_phone_hash(None, None, None) is None


def test_resolve_phone_only_uses_sha256_prefix_7():
    assert resolve_phone_hash(phone="7000000028") == hash_phone("7000000028")


def test_resolve_phone_plus_uses_sha256_prefix_plus7():
    assert (
        resolve_phone_hash(phone_plus="7000000028")
        == hash_phone_plus("7000000028")
    )


def test_resolve_raw_hash_passes_through():
    raw = "b" * 64
    assert resolve_phone_hash(phone_sha256_salt=raw) == raw


def test_precedence_raw_hash_over_plus_over_plain():
    raw = "c" * 64
    assert (
        resolve_phone_hash(
            phone="7111111111",
            phone_plus="7222222222",
            phone_sha256_salt=raw,
        )
        == raw
    )
    assert (
        resolve_phone_hash(phone="7111111111", phone_plus="7222222222")
        == hash_phone_plus("7222222222")
    )


def test_empty_string_falls_through():
    # Empty strings should not take precedence over non-empty ones; they
    # behave like None in the pydantic validators upstream.
    assert resolve_phone_hash(phone="7000000028", phone_plus="") == hash_phone(
        "7000000028"
    )
