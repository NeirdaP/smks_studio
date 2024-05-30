import pytest

from smks_studio.flow.burrow.project.set import SetDressTask
from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask
from tests.fixtures.actions import (
    run_add_work_action_for,
    run_add_task_action_for,
    run_initialize_action_for,
)


@pytest.fixture
def set_with_set_dress(new_set):
    run_add_task_action_for(new_set, task_type=SetDressTask)
    return new_set


def test_set_dress(new_set):
    set_dress_task = run_add_task_action_for(new_set, task_type=SetDressTask)
    work = run_add_work_action_for(set_dress_task)

    # set_dress_task.inputs.update_from_casting_action.run("")
    # print(run_initialize_action_for(work))


def test_set_pre_lighting(set_with_set_dress):
    pre_lighting_task = run_add_task_action_for(
        set_with_set_dress, task_type=MayaConfoRenderTask
    )
    work = run_add_work_action_for(pre_lighting_task)
    # run_initialize_action_for(work)
