from typing import Optional

import pytest

from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.app.session import KabaretSession
from kabaret.flow.value_store import MemoryValueStore
from kabaret.app.session import KabaretSession

import tests.burrow.nomenclature.nomenclature as nomenclature
from smks_kabaret.flow.actors import SmksHomeRoot, SmksFlow
from smks_studio.flow.burrow.project import BurrowProject, ProdTrackerClientChoice
from smks_studio.flow.burrow.project.admin import ProdTrackerSettings
from smks_studio.flow.burrow.project.asset import (
    Asset,
    PropTask,
)
from smks_studio.flow.burrow.project.set import Set
from smks_studio.flow.burrow.project.shot import Shot
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence
from smks_kabaret.flow.cluster import ClusterWithCredentials


class KabaretUnitTestSession(KabaretSession):
    def _set_layout_state(self, state):
        pass

    def _create_actors(self):
        SmksFlow(self)
        ClusterWithCredentials(self)


def create_project(
    session: Optional[KabaretSession] = None, tmp_store_path: Optional[str] = None
) -> BurrowProject:
    # Store values in memory, so it doesn't write any data in a database
    root = ProjectRoot(MemoryValueStore())

    # Hack because it's not set at construction time
    root._project = None

    if session is not None:
        root._session = session

    # Set the prod tracker to NONE
    ProdTrackerSettings.system.get_default_value = lambda: ProdTrackerClientChoice.NONE

    # Create the project
    burrow_project = BurrowProject(parent=root, name=nomenclature.PROJECT_NAME)

    # Setting temporary directory for project files
    if tmp_store_path:
        burrow_project.store.set(tmp_store_path)

    # Set the main DCC
    burrow_project.settings.global_settings.main_dcc.set("MAYA")

    return burrow_project


@pytest.fixture(scope="session")
def kabaret_session() -> KabaretSession:
    return KabaretUnitTestSession(session_name="pytest")


@pytest.fixture(scope="session")
def kabaret_projects_tmp_dir(tmp_path_factory):
    """
    Use a session scoped temporary folder for all the files
    See: https://docs.pytest.org/en/7.1.x/how-to/tmp_path.html
    """
    return tmp_path_factory.mktemp("KABARET_PROJECTS")


@pytest.fixture
def project(kabaret_session, kabaret_projects_tmp_dir) -> BurrowProject:
    """Creates an empty Burrow project with values stored in memory"""
    return create_project(
        session=kabaret_session, tmp_store_path=kabaret_projects_tmp_dir
    )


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
    shot = sequence.shots.add(nomenclature.SHOT_NAME)
    shot.tasks.clear()
    return shot


@pytest.fixture
def new_set(project) -> Set:
    n_set = project.sets.add(nomenclature.SET_NAME)
    n_set.tasks.clear()
    return n_set


@pytest.fixture
def any_asset(project) -> Asset:
    """Return a new asset in case we want to test with any asset type"""
    asset = project.assets.add(
        "TestAsset",
        PropTask,
    )

    asset.tasks.clear()
    return asset
