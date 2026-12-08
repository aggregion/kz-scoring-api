import hashlib
import hmac

from kz_scoring_api.hashing import (
    compute_row_id_full,
    compute_row_id_iin,
    hash_iin,
    hash_phone,
    hash_phone_plus,
)


def test_hash_iin_matches_sha256_of_iin_plus_salt():
    iin = "801217301434"
    salt = "secretsalt20260406"
    assert hash_iin(iin, salt) == hashlib.sha256((iin + salt).encode()).hexdigest()


def test_compute_row_id_iin_is_hmac_of_iin_hash():
    iin = "801217301434"
    salt = "secretsalt20260406"
    salt_pkb = b"\x01" * 32
    iin_hash = hash_iin(iin, salt)
    expected = hmac.new(salt_pkb, iin_hash.encode(), hashlib.sha256).hexdigest()
    assert compute_row_id_iin(salt_pkb, iin, salt) == expected


def test_hash_phone_matches_sha256_with_country_code_prefix():
    # SUBS_KEY_SHA256 = SHA256('7' || SUBS_KEY) — matches the published
    # pre-hashed phone column in beeline _10_26 snapshot (AGG-170).
    phone = "7000000028"
    assert hash_phone(phone) == hashlib.sha256(("7" + phone).encode()).hexdigest()


def test_hash_phone_plus_matches_sha256_with_plus_prefix():
    phone = "7000000028"
    assert hash_phone_plus(phone) == hashlib.sha256(
        ("+7" + phone).encode()
    ).hexdigest()


def test_compute_row_id_full_takes_phone_hash_not_plain():
    # AGG-170: row_id_full concats the phone HASH, not the plain msisdn.
    iin = "801217301434"
    phone = "7000000028"
    salt = "secretsalt20260406"
    salt_pkb = b"\x02" * 32

    iin_hash = hash_iin(iin, salt)
    phone_hash = hash_phone(phone)
    expected = hmac.new(
        salt_pkb, (iin_hash + "|" + phone_hash).encode(), hashlib.sha256
    ).hexdigest()
    assert compute_row_id_full(salt_pkb, iin, phone_hash, salt) == expected


def test_row_id_full_differs_from_plain_phone_variant():
    # Guard against regression to the old `plain phone` signature —
    # row_id_full must now depend on the HASHED phone.
    iin = "801217301434"
    phone = "7000000028"
    salt = "secretsalt20260406"
    salt_pkb = b"\x03" * 32

    iin_hash = hash_iin(iin, salt)
    plain_variant = hmac.new(
        salt_pkb, (iin_hash + "|" + phone).encode(), hashlib.sha256
    ).hexdigest()
    hashed_variant = compute_row_id_full(
        salt_pkb, iin, hash_phone(phone), salt
    )
    assert plain_variant != hashed_variant


def test_row_id_iin_differs_from_row_id_full():
    iin = "801217301434"
    phone_hash = hash_phone("7000000028")
    salt = "secretsalt20260406"
    salt_pkb = b"\x04" * 32
    assert (
        compute_row_id_iin(salt_pkb, iin, salt)
        != compute_row_id_full(salt_pkb, iin, phone_hash, salt)
    )
