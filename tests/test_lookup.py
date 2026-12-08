import pytest

from kz_scoring_api.hashing import (
    compute_row_id_full,
    compute_row_id_iin,
    hash_phone,
)
from kz_scoring_api.pipeline_client import (
    PipelineTimeoutError,
    PipelineUnavailableError,
)


@pytest.mark.asyncio
async def test_lookup_iin_only_found_returns_list(
    settings, fake_pipelines, fake_secrets, lookup_service
):
    salt_pkb = fake_secrets.salt_bytes
    row_id = compute_row_id_iin(salt_pkb, "801217301434", settings.iin_salt)
    fake_pipelines.set(
        row_id,
        "col_a\tcol_b\n1\t2\n3\t4\n",
    )

    result = await lookup_service.lookup("801217301434", None)

    assert result == [
        {"col_a": "1", "col_b": "2"},
        {"col_a": "3", "col_b": "4"},
    ]
    assert fake_pipelines.created[0]["template_id"] == settings.lookup_iin_only_template_id
    assert fake_pipelines.created[0]["context"]["row_id_iin"] == row_id
    assert (
        fake_pipelines.created[0]["context"]["beeline_secrets_url"]
        == settings.beeline_secrets_url_for_pipeline
    )


@pytest.mark.asyncio
async def test_lookup_with_phone_found_returns_object(
    settings, fake_pipelines, fake_secrets, lookup_service
):
    # AGG-170: LookupService.lookup's 2nd arg is now the already-hashed
    # msisdn (SUBS_KEY_SHA256), resolved at the HTTP-boundary layer.
    salt_pkb = fake_secrets.salt_bytes
    phone_hash = hash_phone("7000000028")
    row_id = compute_row_id_full(
        salt_pkb, "801217301434", phone_hash, settings.iin_salt,
    )
    fake_pipelines.set(row_id, "x\n42\n")

    result = await lookup_service.lookup("801217301434", phone_hash)

    assert result == {"x": "42"}
    assert (
        fake_pipelines.created[0]["template_id"]
        == settings.lookup_iin_phone_template_id
    )
    assert fake_pipelines.created[0]["context"]["row_id_full"] == row_id


@pytest.mark.asyncio
async def test_lookup_iin_only_not_found_returns_none(lookup_service):
    result = await lookup_service.lookup("801217301434", None)
    assert result is None


@pytest.mark.asyncio
async def test_lookup_with_phone_not_found_returns_none(lookup_service):
    result = await lookup_service.lookup(
        "801217301434", hash_phone("7000000028"),
    )
    assert result is None


@pytest.mark.asyncio
async def test_lookup_timeout_propagates(
    settings, fake_pipelines, fake_secrets, lookup_service
):
    salt_pkb = fake_secrets.salt_bytes
    row_id = compute_row_id_iin(salt_pkb, "801217301434", settings.iin_salt)
    fake_pipelines.set(row_id, PipelineTimeoutError("timed out"))

    with pytest.raises(PipelineTimeoutError):
        await lookup_service.lookup("801217301434", None)


@pytest.mark.asyncio
async def test_lookup_many_collects_per_item_errors(
    settings, fake_pipelines, fake_secrets, lookup_service
):
    salt_pkb = fake_secrets.salt_bytes
    a_row = compute_row_id_iin(salt_pkb, "111111111111", settings.iin_salt)
    b_row = compute_row_id_iin(salt_pkb, "222222222222", settings.iin_salt)
    fake_pipelines.set(a_row, "z\n9\n")
    fake_pipelines.set(b_row, PipelineUnavailableError("upstream gone"))

    out = await lookup_service.lookup_many(
        [("111111111111", None), ("222222222222", None)]
    )

    assert out[0] == [{"z": "9"}]
    assert isinstance(out[1], PipelineUnavailableError)


@pytest.mark.asyncio
async def test_lookup_with_scoring_adds_hh_cg_pd_and_scores(
    settings, fake_pipelines, fake_secrets, lookup_service_with_scoring
):
    salt_pkb = fake_secrets.salt_bytes
    row_id = compute_row_id_iin(salt_pkb, "801217301434", settings.iin_salt)
    # HH scorer sums a+b (=0.5 → pd_to_score=500);
    # CG scorer takes c (=0.9 → pd_to_score=341)
    fake_pipelines.set(row_id, "a\tb\tc\n0.1\t0.4\t0.9\n")

    result = await lookup_service_with_scoring.lookup("801217301434", None)

    assert len(result) == 1
    row = result[0]
    assert row["a"] == "0.1"
    assert row["b"] == "0.4"
    assert row["c"] == "0.9"
    assert row["HH_pd"] == pytest.approx(0.5)
    assert row["HH_score"] == 500
    assert row["CG_pd"] == pytest.approx(0.9)
    assert row["CG_score"] == 342


@pytest.mark.asyncio
async def test_lookup_with_scoring_handles_missing_features(
    settings, fake_pipelines, fake_secrets, lookup_service_with_scoring
):
    salt_pkb = fake_secrets.salt_bytes
    row_id = compute_row_id_iin(salt_pkb, "801217301434", settings.iin_salt)
    # 'b' absent from row → NaN in feature vector; FakeBooster sums non-nan cells,
    # so HH_pd = 0.1 (→ 659), CG_pd = 0.5 (→ 500).
    fake_pipelines.set(row_id, "a\tc\n0.1\t0.5\n")

    result = await lookup_service_with_scoring.lookup("801217301434", None)

    assert result[0]["HH_pd"] == pytest.approx(0.1)
    assert result[0]["HH_score"] == 658
    assert result[0]["CG_pd"] == pytest.approx(0.5)
    assert result[0]["CG_score"] == 500


@pytest.mark.asyncio
async def test_lookup_without_scoring_leaves_rows_untouched(
    settings, fake_pipelines, fake_secrets, lookup_service
):
    salt_pkb = fake_secrets.salt_bytes
    row_id = compute_row_id_iin(salt_pkb, "801217301434", settings.iin_salt)
    fake_pipelines.set(row_id, "a\tb\n1\t2\n")

    result = await lookup_service.lookup("801217301434", None)

    assert result == [{"a": "1", "b": "2"}]
    assert "HH_pd" not in result[0]
    assert "HH_score" not in result[0]
    assert "CG_pd" not in result[0]
    assert "CG_score" not in result[0]
