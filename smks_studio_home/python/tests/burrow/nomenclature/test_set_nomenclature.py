import re

import pytest

import tests.burrow.nomenclature.nomenclature as nomenclature
from smks_studio.flow.burrow.project.set import Set
from tests.burrow.nomenclature.utils import (
    collect_product_and_work_types_tests_for,
    IGNORE_PRODUCT_FOLDER_TYPES,
)
from tests.fixtures.entities import create_project


def create_set() -> Set:
    project = create_project()
    return project.sets.add(nomenclature.SET_NAME)


(
    SET_TASK_TYPE_WORK_TYPES,
    SET_TASK_TYPE_PRODUCT_TYPES,
) = collect_product_and_work_types_tests_for(get_entity=create_set)


@pytest.mark.parametrize("task_type, work_type", SET_TASK_TYPE_WORK_TYPES)
def test_set_task_work_nomenclature(new_set, task_type, work_type):
    task = new_set.tasks.add(f"T{task_type.__name__}", task_type)
    work = task.works.add("", work_type)
    work_file_path_basename = work.file.path_basename()

    assert re.fullmatch(nomenclature.SET_WORK, work_file_path_basename)


@pytest.mark.parametrize("task_type, product_type", SET_TASK_TYPE_PRODUCT_TYPES)
def test_shot_task_product_nomenclature(new_set, task_type, product_type):
    """
    Test that each product filename for every shot task is correct
    """
    task = new_set.tasks.add(f"T{task_type.__name__}", task_type)
    product = task.products.add(f"P{product_type.__name__}", product_type)

    # If the product is a folder we test without an extension
    pattern = (
        nomenclature.SET_PRODUCT
        if any([isinstance(product, cls) for cls in IGNORE_PRODUCT_FOLDER_TYPES])
        else nomenclature.SET_PRODUCT_EXT
    )

    assert re.fullmatch(pattern, product.file.path_basename())
