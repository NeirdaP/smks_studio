import pytest

from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.flow.value_store import MemoryValueStore
from kabaret.app.session import KabaretSession

import tests.burrow.nomenclature.nomenclature as nomenclature
from smks_kabaret.flow.actors import SmksHomeRoot, SmksFlow
from smks_studio.flow.burrow.project import BurrowProject
from smks_studio.flow.burrow.project.asset import (
    Asset,
    PropTask,
)
from smks_studio.flow.burrow.project.shot import Shot
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence


def create_project() -> BurrowProject:
    root = ProjectRoot(MemoryValueStore())
    # Hack because it's not set at construction time
    root._project = None
    return BurrowProject(parent=root, name=nomenclature.PROJECT_NAME)


@pytest.fixture
def project() -> BurrowProject:
    """Creates an empty Burrow project with values stored in memory"""
    return create_project()


@pytest.fixture
def home_root() -> SmksHomeRoot:
    """Creates a Kabaret Test session"""
    session = KabaretSession("PyTest Session", debug=True)
    flow = SmksFlow(session)
    flow.init_memory_store()
    flow.create_project("UnitTestProject", "dev_studio.flow.unittest_project.UnittestProject")
    return flow.home_root()


@pytest.fixture
def film(project) -> Film:
    return project.films.add(nomenclature.FILM_NAME)


@pytest.fixture
def sequence(film) -> Sequence:
    return film.sequences.add(nomenclature.SEQUENCE_NAME)


@pytest.fixture
def shot(sequence) -> Shot:
    return sequence.shots.add(nomenclature.SHOT_NAME)


@pytest.fixture
def any_asset(project) -> Asset:
    """Return a new asset in case we want to test with any asset type"""
    return project.assets.add(
        "TestAsset",
        PropTask,
    )
