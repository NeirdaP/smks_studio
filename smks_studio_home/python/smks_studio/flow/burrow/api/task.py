from . import exception
from smks_studio.flow.common.entity import Entity
from smks_studio.flow.common.task import Task
from smks_studio.flow.burrow.project.asset import Asset
from smks_studio.flow.burrow.project.set import Set
from smks_studio.flow.burrow.project.shot.sequence import Sequence, Shot

ALL_TASKS_TYPES = dict()

for available_task_types in (
        Asset.AVAILABLE_TASK_TYPES,
        Set.AVAILABLE_TASK_TYPES,
        Sequence.AVAILABLE_TASK_TYPES,
        Shot.AVAILABLE_TASK_TYPES):
    ALL_TASKS_TYPES.update(available_task_types)


def get_task(entity, task_type, create=False):
    """

    Args:
        entity (Entity): entity object to get the task from (Asset, Set, Sequence or Shot)
        task_type (str|Task): type of the task to get
        create (bool): If True, creates the task if it does not exist,
                       else a TaskNotFoundException is raised

    Returns:
        (Task): task
    """
    if type(task_type) is str:
        task_type = get_task_type(task_type)

    task = entity.get_task_of_type(task_type, create=create)
    if not task:
        raise exception.TaskNotFoundException(f"Task of type '{task_type}' was not found in entity '{entity}'")

    return task


def get_task_type(task_type_name):

    task = ALL_TASKS_TYPES.get(task_type_name)
    if not task:
        raise exception.TaskNotFoundException(f"Task type '{task_type_name}' was not found")

    return task
