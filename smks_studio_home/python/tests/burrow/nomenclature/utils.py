from typing import Type, List, Tuple, Callable, Union

from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.project.set import Set
from smks_studio.flow.burrow.project.shot import Shot
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

IGNORE_PRODUCT_FOLDER_TYPES = [
    FolderProduct,
    HoudiniFxBlastProduct,
    MayaAnimBlastProduct,
]


def collect_product_and_work_types_tests_for(
    get_entity: Callable[[], Union[Set, Shot]]
):
    task_type_product_types: List[Tuple[Type[ProductTask], Type[Product]]] = []
    task_type_work_types: List[Tuple[Type[ProductTask], Type[Work]]] = []

    entity = get_entity()

    for task_type in entity.available_task_types().values():
        task: task_type = entity.tasks.add(f"T{task_type.__name__}", task_type)

        # Gather all product types for each task type
        for product_type in task.available_product_types():
            task_type_product_types.append((task_type, product_type))

        # Gather all work types for each task type
        for work_type in task.available_work_types():
            task_type_work_types.append((task_type, work_type))

    return task_type_work_types, task_type_product_types
