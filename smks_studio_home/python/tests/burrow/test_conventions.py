import re
from typing import Type

import pytest
from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.flow.value_store import MemoryValueStore

from smks_studio.flow.burrow.project import BurrowProject
from smks_studio.flow.burrow.project.asset import Asset, AssetProductTask, \
    LibraryTask, SurfacingTask, PropTask, MattePaintingTask, FXAssetTask, CharTask, SetTask, CameraAsset, SetupTask, \
    FacialTask, ModTask
from smks_studio.flow.burrow.project.shot import Shot, LayoutTask, CameraTask, ConfoLayoutTask, ConfoAnimTask, \
    LightingTask, FXTask, CompTask, PolishTask
from smks_studio.flow.burrow.project.shot.anim import BaseAnimTask
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct, FolderProduct
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from tests.burrow import naming_convention

ASSET_TYPES = [
    LibraryTask,
    PropTask,
    MattePaintingTask,
    FXAssetTask,
    CharTask,
    SetTask,
    CameraAsset
]

ASSET_PRODUCT_TYPES = [
    SurfacingTask,
    SetupTask,
    FacialTask,
    ModTask,
]

SHOT_PRODUCT_TYPES = [
    CameraTask,
    LayoutTask,
    BaseAnimTask,
    ConfoLayoutTask,
    ConfoAnimTask,
    LightingTask,
    FXTask,
    CompTask,
    PolishTask,
]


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


@pytest.mark.parametrize("asset_type", ASSET_TYPES)
@pytest.mark.parametrize("product_task_type", ASSET_PRODUCT_TYPES)
def test_assets_conventions_for_task(asset_type: Type[Asset], product_task_type: Type[AssetProductTask]):
    asset = create_asset(asset_type, "assetNameCamel")
    task: AssetProductTask = asset.tasks.add("TaskName", product_task_type)

    # Testing work conventions
    work_file: Work = task.default_work()
    assert re.fullmatch(naming_convention.ASSET_WORK, work_file.file.path_basename())

    # Testing product conventions (using default product)
    product: BaseProduct = task.default_product()

    # If the product is a folder we test without an extension
    if isinstance(product, FolderProduct):
        pattern = naming_convention.ASSET_PRODUCT
    else:
        pattern = naming_convention.ASSET_PRODUCT_EXT

    assert re.fullmatch(pattern, product.file.path_basename())


@pytest.mark.parametrize("product_task_type", SHOT_PRODUCT_TYPES)
def test_shot_conventions_for_task(product_task_type: Type[ShotProductTask]):
    shot = create_shot("SH0010")
    task: ShotProductTask = shot.tasks.add("TaskName", product_task_type)

    # Testing shot task work
    work_file: Work = task.default_work()
    assert re.fullmatch(naming_convention.SHOT_WORK, work_file.file.path_basename())

    # Testing shot task product
    product = task.default_product()

    if product:
        if isinstance(product, FolderProduct):
            pattern = naming_convention.SHOT_PRODUCT
        else:
            pattern = naming_convention.SHOT_PRODUCT_EXT

        assert re.fullmatch(pattern, product.file.path_basename())
