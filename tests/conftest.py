from pathlib import Path

import pytest

from pipeline.score import PipelineInputs, load_inputs
from pipeline.scoring import ScoringResult, score_markets
from tests.make_fixtures import write_fixtures


@pytest.fixture(autouse=True)
def never_reach_the_real_warehouse(monkeypatch: pytest.MonkeyPatch) -> None:
    """The environment wins over .env, so a dead local port shadows any real proxy URL.

    A developer's .env holds the interview token and proxy URL; a test that built a client
    from the environment would otherwise start the challenge clock.
    """
    monkeypatch.setenv("PIPELINE_MCP_URL", "http://127.0.0.1:9/tests-never-reach-the-warehouse")
    monkeypatch.setenv("MCP_BEARER_TOKEN", "test-token")


@pytest.fixture(scope="session")
def fixture_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A fresh copy of the synthetic tree, so tests never write into tests/fixtures."""
    return write_fixtures(tmp_path_factory.mktemp("fixtures"))


@pytest.fixture(scope="session")
def inputs(fixture_root: Path) -> PipelineInputs:
    return load_inputs(fixture_root)


@pytest.fixture(scope="session")
def result(inputs: PipelineInputs) -> ScoringResult:
    return score_markets(inputs.markets, inputs.signals)
