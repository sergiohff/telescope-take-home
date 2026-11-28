from pathlib import Path

import pytest

from pipeline.score import PipelineInputs, load_inputs
from pipeline.scoring import ScoringResult, score_markets
from tests.make_fixtures import write_fixtures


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
