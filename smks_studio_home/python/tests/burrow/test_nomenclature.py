import re
from typing import Type, List, Tuple

import pytest
from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.flow.value_store import MemoryValueStore

import tests.burrow.nomenclature as nomenclature
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.project import BurrowProject
from smks_studio.flow.burrow.project.asset import (
    Asset,
    LibraryTask,
    PropTask,
    MattePaintingTask,
    FXAssetTask,
    CharTask,
    SetTask,
    CameraAsset,
)
from smks_studio.flow.burrow.project.shot import Shot
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


ASSET_TYPES = [
    LibraryTask,
    PropTask,
    MattePaintingTask,
    FXAssetTask,
    CharTask,
    SetTask,
    CameraAsset,
]


def create_project() -> BurrowProject:
    root = ProjectRoot(MemoryValueStore())
    # Hack because it's not set at construction time
    root._project = None
    return BurrowProject(parent=root, name="PROJ")


@pytest.fixture
def project() -> BurrowProject:
    return create_project()


@pytest.fixture
def film(project) -> Film:
    return project.films.add(nomenclature.FILM_NAME)


@pytest.fixture
def sequence(film) -> Sequence:
    return film.sequences.add(nomenclature.SEQUENCE_NAME)


@pytest.fixture
def shot(sequence) -> Shot:
    return sequence.shots.add(nomenclature.SHOT_NAME)


def collect_asset_tests():
    asset_type_task_type_work_types: List[
        Tuple[Type[Asset], Type[ProductTask], Type[Work]]
    ] = []
    asset_type_task_type_product_types: List[
        Tuple[Type[Asset], Type[ProductTask], Type[Product]]
    ] = []
    project = create_project()

    for asset_type in ASSET_TYPES:
        asset = project.assets.add(f"A{asset_type.__name__}", asset_type)

        for task_type in asset.available_task_types().values():
            task = asset.tasks.add(f"T{task_type.__name__}", task_type)

            # Gather all work types for each asset task type
            for work_type in task.available_work_types():
                asset_type_task_type_work_types.append(
                    (asset_type, task_type, work_type)
                )

            # Gather all product types for each asset task type
            for product_type in task.available_product_types():
                asset_type_task_type_product_types.append(
                    (asset_type, task_type, product_type)
                )

    return asset_type_task_type_work_types, asset_type_task_type_product_types


def collect_shot_tests():
    shot_task_type_product_types: List[Tuple[Type[ProductTask], Type[Product]]] = []
    shot_task_type_work_types: List[Tuple[Type[ProductTask], Type[Work]]] = []

    project = create_project()
    film: Film = project.films.add(nomenclature.FILM_NAME)
    sequence: Sequence = film.sequences.add(nomenclature.SEQUENCE_NAME)
    shot = sequence.shots.add(nomenclature.SHOT_NAME)

    for task_type in shot.available_task_types().values():
        task = shot.tasks.add(f"T{task_type.__name__}", task_type)

        # Gather all product types for each task type
        for product_type in task.available_product_types():
            shot_task_type_product_types.append((task_type, product_type))

        # Gather all work types for each task type
        for work_type in task.available_work_types():
            shot_task_type_work_types.append((task_type, work_type))

    return shot_task_type_work_types, shot_task_type_product_types


(
    ASSET_TYPE_TASK_TYPE_WORK_TYPES,
    ASSET_TYPE_TASK_TYPE_PRODUCT_TYPES,
) = collect_asset_tests()
SHOT_TASK_TYPE_WORK_TYPES, SHOT_TASK_TYPE_PRODUCT_TYPES = collect_shot_tests()


@pytest.mark.parametrize(
    "asset_type, task_type, work_type", ASSET_TYPE_TASK_TYPE_WORK_TYPES
)
def test_asset_task_work_nomenclature(project, asset_type, task_type, work_type):
    asset = project.assets.add(f"A{asset_type.__name__}", asset_type)
    task = asset.tasks.add(f"T{task_type.__name__}", task_type)
    work = task.works.add("", work_type)
    work_file_path_basename = work.file.path_basename()

    assert re.fullmatch(nomenclature.ASSET_WORK, work_file_path_basename)


@pytest.mark.parametrize(
    "asset_type, task_type, product_type", ASSET_TYPE_TASK_TYPE_PRODUCT_TYPES
)
def test_asset_task_product_nomenclature(project, asset_type, task_type, product_type):
    asset = project.assets.add(f"A{asset_type.__name__}", asset_type)
    task = asset.tasks.add(f"T{task_type.__name__}", task_type)
    product = task.products.add(f"P{product_type.__name__}", product_type)

    # If the product is a folder we test without an extension
    pattern = (
        nomenclature.ASSET_PRODUCT
        if isinstance(product, FolderProduct)
        else nomenclature.ASSET_PRODUCT_EXT
    )

    assert re.fullmatch(pattern, product.file.path_basename())


@pytest.mark.parametrize("task_type, work_type", SHOT_TASK_TYPE_WORK_TYPES)
def test_shot_task_work_nomenclature(shot, task_type, work_type):
    task: ProductTask = shot.tasks.add(f"T{task_type.__name__}", task_type)
    work = task.works.add("", work_type)
    work_file_path_basename = work.file.path_basename()

    assert re.fullmatch(nomenclature.SHOT_WORK, work_file_path_basename)


@pytest.mark.parametrize("task_type, product_type", SHOT_TASK_TYPE_PRODUCT_TYPES)
def test_shot_task_product_nomenclature(shot, task_type, product_type):
    task = shot.tasks.add(f"T{task_type.__name__}", task_type)
    product = task.products.add(f"P{product_type.__name__}", product_type)

    folder_types = [FolderProduct, HoudiniFxBlastProduct, MayaAnimBlastProduct]

    # If the product is a folder we test without an extension
    pattern = (
        nomenclature.SHOT_PRODUCT
        if any([isinstance(product, cls) for cls in folder_types])
        else nomenclature.SHOT_PRODUCT_EXT
    )

    assert re.fullmatch(pattern, product.file.path_basename())
