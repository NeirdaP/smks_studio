import re
from typing import Type, List, Tuple

import pytest

import tests.burrow.nomenclature.nomenclature as nomenclature
from smks_studio.flow.burrow.project.shot import Shot
from smks_studio.flow.burrow.project.shot.film import Film
from smks_studio.flow.burrow.project.shot.sequence import Sequence
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from tests.burrow.nomenclature.utils import (
    collect_product_and_work_types_tests_for,
    IGNORE_PRODUCT_FOLDER_TYPES,
)
from tests.fixtures.entities import create_project


def create_shot() -> Shot:
    project = create_project()
    film: Film = project.films.add(nomenclature.FILM_NAME)
    sequence: Sequence = film.sequences.add(nomenclature.SEQUENCE_NAME)
    return sequence.shots.add(nomenclature.SHOT_NAME)


def collect_shot_tests():
    shot_task_type_product_types: List[Tuple[Type[ProductTask], Type[Product]]] = []
    shot_task_type_work_types: List[Tuple[Type[ProductTask], Type[Work]]] = []

    project = create_project()
    film: Film = project.films.add(nomenclature.FILM_NAME)
    sequence: Sequence = film.sequences.add(nomenclature.SEQUENCE_NAME)
    shot = sequence.shots.add(nomenclature.SHOT_NAME)

    for task_type in shot.available_task_types().values():
        task: task_type = shot.tasks.add(f"T{task_type.__name__}", task_type)

        # Gather all product types for each task type
        for product_type in task.available_product_types():
            shot_task_type_product_types.append((task_type, product_type))

        # Gather all work types for each task type
        for work_type in task.available_work_types():
            shot_task_type_work_types.append((task_type, work_type))

    return shot_task_type_work_types, shot_task_type_product_types


(
    SHOT_TASK_TYPE_WORK_TYPES,
    SHOT_TASK_TYPE_PRODUCT_TYPES,
) = collect_product_and_work_types_tests_for(get_entity=create_shot)


@pytest.mark.parametrize("task_type, work_type", SHOT_TASK_TYPE_WORK_TYPES)
def test_shot_task_work_nomenclature(shot, task_type, work_type):
    """
    Test that each work type filename for each shot task is correct
    """
    task: ProductTask = shot.tasks.add(f"T{task_type.__name__}", task_type)
    work = task.works.add("", work_type)
    work_file_path_basename = work.file.path_basename()

    assert re.fullmatch(nomenclature.SHOT_WORK, work_file_path_basename)


@pytest.mark.parametrize("task_type, product_type", SHOT_TASK_TYPE_PRODUCT_TYPES)
def test_shot_task_product_nomenclature(shot, task_type, product_type):
    """
    Test that each product filename for every shot task is correct
    """
    task = shot.tasks.add(f"T{task_type.__name__}", task_type)
    product = task.products.add(f"P{product_type.__name__}", product_type)

    # If the product is a folder we test without an extension
    pattern = (
        nomenclature.SHOT_PRODUCT
        if any([isinstance(product, cls) for cls in IGNORE_PRODUCT_FOLDER_TYPES])
        else nomenclature.SHOT_PRODUCT_EXT
    )

    assert re.fullmatch(pattern, product.file.path_basename())
