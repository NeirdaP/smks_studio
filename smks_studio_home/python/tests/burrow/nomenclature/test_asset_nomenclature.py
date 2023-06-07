import re
from typing import Type, List, Tuple

import pytest

import tests.burrow.nomenclature.nomenclature as nomenclature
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
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from tests.fixtures.entities import create_project

ASSET_TYPES = [
    LibraryTask,
    PropTask,
    MattePaintingTask,
    FXAssetTask,
    CharTask,
    SetTask,
    CameraAsset,
]


def collect_asset_tests():
    asset_type_task_type_work_types: List[
        Tuple[Type[Asset], Type[ProductTask], Type[Work]]
    ] = []
    asset_type_task_type_product_types: List[
        Tuple[Type[Asset], Type[ProductTask], Type[Product]]
    ] = []
    project = create_project()

    for asset_type in ASSET_TYPES:
        asset: Asset = project.assets.add(f"A{asset_type.__name__}", asset_type)

        for task_type in asset.available_task_types().values():
            task: task_type = asset.tasks.add(f"T{task_type.__name__}", task_type)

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


# Collecting test cases (available work/product types for asset/shot)
(
    ASSET_TYPE_TASK_TYPE_WORK_TYPES,
    ASSET_TYPE_TASK_TYPE_PRODUCT_TYPES,
) = collect_asset_tests()


@pytest.mark.parametrize(
    "asset_type, task_type, work_type", ASSET_TYPE_TASK_TYPE_WORK_TYPES
)
def test_asset_task_work_nomenclature(project, asset_type, task_type, work_type):
    """
    Test that each work type filename for each task / asset type is correct
    """
    asset = project.assets.add(f"A{asset_type.__name__}", asset_type)
    task = asset.tasks.add(f"T{task_type.__name__}", task_type)
    work = task.works.add("", work_type)
    work_file_path_basename = work.file.path_basename()

    assert re.fullmatch(nomenclature.ASSET_WORK, work_file_path_basename)


@pytest.mark.parametrize(
    "asset_type, task_type, product_type", ASSET_TYPE_TASK_TYPE_PRODUCT_TYPES
)
def test_asset_task_product_nomenclature(project, asset_type, task_type, product_type):
    """
    Test that each product filename for each asset task is correct
    """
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
