import os.path
import shutil

import gazu.project
import pytest

from smks_kabaret.flow.actors import SmksHomeRoot
from smks_studio.flow.burrow.project import BurrowProject

TEST_PATH = r"C:\_PYTEST_PROJECTS_"
PROJECT_NAME = "PyTestProject"


def clean_for_create_project():
    from smks_studio.flow.common.prod_trackers.kitsu import KitsuClient

    shutil.rmtree(TEST_PATH, ignore_errors=True)
    gazu.client.set_host("%s/api" % KitsuClient.kitsu_url.get_default_value())
    gazu.log_in(KitsuClient.login.get_default_value(), KitsuClient._password.get_default_value())

    try:
        gazu_project = gazu.project.get_project_by_name(PROJECT_NAME)
        if not gazu_project:
            raise ValueError("this project does not exist")
    except Exception as e:
        print(e)
    else:
        gazu.project.close_project(gazu_project)
        gazu.project.remove_project(gazu_project, force=True)


@pytest.fixture
def create_project_context():
    clean_for_create_project()
    yield


def test_run_create_project(create_project_context, home_root: SmksHomeRoot):
    action = home_root.Home.create_burrow_project

    action.projects_store.set(TEST_PATH)
    action.project_name.set(PROJECT_NAME)
    action.initialize_project.set(True)
    action.initialize_kitsu.set(True)

    action.run(action.OK)
    assert home_root.Home.projects.has_mapped_name(PROJECT_NAME)

    action.wait_for_fred()

    project = home_root.Home.projects.get_mapped(PROJECT_NAME)  # type: BurrowProject
    assert project.name() == PROJECT_NAME
    assert project.path().startswith(action.projects_store.get())

    assert os.path.isdir(project.path())

    project.production_tracker_client()
    assert gazu.project.get_project_by_name(project.name())
