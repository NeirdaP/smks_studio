from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.common.task.product_task import ProductTask

from . import task
from . import exception

ALL_PRODUCTS_TYPES = dict()
for available_task_type in task.ALL_TASKS_TYPES.values():
    for available_product_type in available_task_type.AVAILABLE_PRODUCT_TYPES:
        ALL_PRODUCTS_TYPES[available_product_type.TYPENAME] = available_product_type


def get_product(task_object, product_type, create=False):
    """

    Args:
        task_object (ProductTask):
        product_type (type|str):
        create (bool): If True and product does not exist, creates it,
                       else, raises ProductNotFoundException

    Returns:
        (ProductTask): Product

    """
    if type(product_type) is str:
        product_type = get_product_type(product_type)

    product = task_object.get_product_of_type(product_type, create)
    if not product:
        raise exception.ProductNotFoundException(
            f"No product of type '{product_type.TYPENAME}' found for task '{task_object.oid()}'"
        )
    return product


def get_product_type(product_type_name):
    try:
        return ALL_PRODUCTS_TYPES[product_type_name]
    except KeyError:
        raise exception.ProductNotFoundException(f"Product type '{product_type_name}' does not exist")


def get_all_products_types_names():
    return ALL_PRODUCTS_TYPES.keys()


def get_available_product_types_for_task(task_type):
    """
    Args:
        task_type (str|ProductTask): task type to get available product_types

    Returns:
        (Product): Product type
    """
    if type(task_type) is str:
        task_type = task.get_task_type(task_type)

    return task_type.AVAILABLE_PRODUCT_TYPES


def get_product_default_name(task_object, product_type):
    """

    Args:
        task_object (ProductTask):
        product_type (type or str): Product type

    Returns:
        (str): Default name for the given product type and task

    """
    if type(product_type) is str:
        product_type = get_product_type(product_type)
    base_name = task_object.get_default_product_name()
    return task_object.products.get_product_basename(base_name, product_type)


