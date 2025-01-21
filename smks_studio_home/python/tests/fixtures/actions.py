import os.path
from typing import Type, TypeVar

from smks_studio.flow.common.task import Task
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.common.task.tasks import AddTask
from smks_studio.flow.common.entity import Entity
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

TTask = TypeVar("TTask", bound=Task)


def run_add_task_action_for(entity: Entity, task_type: Type[TTask]) -> TTask:
    """
    Manually run the add_task action for an entity (shot, asset, set...) and a provided task type
    Returns the added task
    """
    task_name = task_type.TYPENAME

    add_task_action: AddTask = entity.tasks.add_task
    add_task_action.task_type.set(task_name)
    add_task_action.connect_to_prod_tracker.set(False)
    add_task_action.run("")

    assert entity.tasks.has_mapped_name(task_name)
    return entity.tasks.get_mapped(task_name)


def run_add_work_action_for(task: ProductTask) -> Work:
    """
    Manually run the add_work action for an entity (shot, asset, set...) with the default work type
    """
    add_work_action = task.works.add_work_file

    # Explicitly call choices() to set default value
    add_work_action.type.choices()

    add_work_action.allow_context("tests")
    work_name = f"{add_work_action.filename.get()}01"

    add_work_action.run("")

    # Make sure the work was created
    assert_msg = f"Can't find {work_name} in current works: {task.works.mapped_names()}"
    assert work_name in task.works.mapped_names(), assert_msg

    return task.works.get_mapped(work_name)


def run_initialize_action_for(work: Work, publish=False, validate=False) -> str:
    initialize_action = work.initialize_action

    initialize_action.publish.set(publish)
    initialize_action.make_prod_ready.set(validate)

    job = initialize_action.run("")
    job.wait()

    work_path = work.file.path()
    assert os.path.isfile(work_path)
    return work_path
