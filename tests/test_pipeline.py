import pytest
from src.pipeline import Pipeline


@pytest.mark.asyncio
async def test_pipeline_execute_dry_run():
    pipeline = Pipeline()

    run = await pipeline.execute(dry_run=True)

    assert run is not None
    assert hasattr(run, "status")
    assert hasattr(run, "run_id")


def test_safe_call_with_none_returns_fallback():
    pipeline = Pipeline()

    result = pipeline._safe_call(
        None,
        "missing",
        fallback={"status": "fallback"}
    )

    assert result == {"status": "fallback"}
