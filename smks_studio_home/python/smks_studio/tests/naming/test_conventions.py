import re
from typing import Type

import pytest
from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.flow.value_store import MemoryValueStore

from smks_studio.flow.burrow.project import BurrowProject
from smks_studio.flow.burrow.project.asset import Asset, SurfacingTask, SetupTask, FacialTask, AssetProductTask, \
    LibraryTask, PropTask, MattePaintingTask, FXAssetTask, SetTask, CameraAsset
from smks_studio.flow.burrow.project.asset import CharTask
from smks_studio.flow.burrow.project.asset.mod import ModTask
from smks_studio.flow.burrow.project.shot import Shot, LayoutTask, CameraTask, ConfoLayoutTask, ConfoAnimTask, \
    LightingTask, FXTask, CompTask, PolishTask
from smks_studio.flow.burrow.project.shot.anim import BaseAnimTask
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.tests.naming.naming_convention import ASSET_WORK, SHOT_WORK


def create_project() -> BurrowProject:
    root = ProjectRoot(MemoryValueStore())
    # Hack because it's not set at construction time
    root._project = None
    return BurrowProject(parent=root, name="PROJ")


def create_asset(asset_type: Type[Asset], name: str) -> Asset:
    project = create_project()
    return asset_type(parent=project, name=name)


def create_shot(name: str) -> Shot:
    project = create_project()
    film: Film = project.films.add("PROJ001")
    sequence: Sequence = film.sequences.add("SEQ0001")
    return sequence.shots.add(name)


@pytest.mark.parametrize("asset_type", [
    LibraryTask,
    PropTask,
    MattePaintingTask,
    FXAssetTask,
    CharTask,
    SetTask,
    CameraAsset
])
@pytest.mark.parametrize("product_task_type", [
    SurfacingTask,
    SetupTask,
    FacialTask,
    ModTask,
])
def test_assets_conventions_for_task(asset_type: Type[Asset], product_task_type: Type[AssetProductTask]):
    asset = create_asset(asset_type, "assetNameCamel")
    task: AssetProductTask = asset.tasks.add("TaskName", product_task_type)

    work_file: Work = task.default_work()
    work_file_basename: str = work_file.file.path_basename()

    assert re.fullmatch(ASSET_WORK, work_file_basename)


@pytest.mark.parametrize("product_task_type", [
    CameraTask,
    LayoutTask,
    BaseAnimTask,
    ConfoLayoutTask,
    ConfoAnimTask,
    LightingTask,
    FXTask,
    CompTask,
    PolishTask,
])
def test_shot_conventions_for_task(product_task_type: Type[ShotProductTask]):
    shot = create_shot("SH0010")
    task: ShotProductTask = shot.tasks.add("TaskName", product_task_type)

    work_file: Work = task.default_work()
    work_file.initialize()
    work_file_basename = work_file.file.path_basename()

    assert re.fullmatch(SHOT_WORK, work_file_basename)
