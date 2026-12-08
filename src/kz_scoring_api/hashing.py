import hashlib
import hmac


def hash_iin(iin: str, iin_salt: str) -> str:
    return hashlib.sha256((iin + iin_salt).encode()).hexdigest()


def hash_phone(phone: str) -> str:
    """SUBS_KEY_SHA256 = SHA256('7' || SUBS_KEY).

    Matches the pre-hashed `SUBS_KEY_SHA256` column that beeline-team
    publishes in `default.iin_features_10_26` / `cg_hh_10_26` (AGG-170):
    SUBS_KEY is the 10-digit raw msisdn (no country-code prefix in the
    source UInt64), and the published hash prepends "7" to shift it to
    the 11-digit country-formatted form before SHA-256. No salt.

    Expected input: the same raw 10-digit `phone` string a client was
    previously passing through to row_id_full as-is.
    """
    return hashlib.sha256(("7" + phone).encode()).hexdigest()


def hash_phone_plus(phone: str) -> str:
    """SUBS_KEY_PLUS_SHA256 = SHA256('+7' || SUBS_KEY).

    Twin of :func:`hash_phone` using the `+7`-prefixed form. Same
    10-digit raw input; prefix is the only thing that differs. Not
    currently used by `rebuild_pkb_only` (which stores the non-plus
    form), but exposed so a caller holding `+7`-formatted data can
    keep it symmetric with the other channel.
    """
    return hashlib.sha256(("+7" + phone).encode()).hexdigest()


def compute_row_id_iin(salt_pkb: bytes, iin: str, iin_salt: str) -> str:
    iin_hash = hash_iin(iin, iin_salt)
    return hmac.new(salt_pkb, iin_hash.encode(), hashlib.sha256).hexdigest()


def compute_row_id_full(
    salt_pkb: bytes, iin: str, phone_hash: str, iin_salt: str,
) -> str:
    """HMAC-SHA256 over `SHA256(iin||iin_salt) || "|" || phone_hash`.

    AGG-170 signature change: the caller now passes the phone hash
    (hex string, 64 chars — whatever SHA-256-of-phone scheme matched
    the writer), not the plain msisdn. The previous
    `(salt_pkb, iin, phone_plain, iin_salt)` signature broke silently
    on _10_26 snapshot because rebuild's encrypt task writes
    row_id_full against SUBS_KEY_SHA256 — HMAC'ing with plain phone on
    the lookup side never matched.

    Callers resolve plain phone → hash at the API-boundary layer (see
    `app._resolve_phone_hash` and `lookup._resolve_phone_hash`), so
    this function stays agnostic of which prefix/salt scheme produced
    `phone_hash`.
    """
    iin_hash = hash_iin(iin, iin_salt)
    return hmac.new(
        salt_pkb, (iin_hash + "|" + phone_hash).encode(), hashlib.sha256,
    ).hexdigest()
