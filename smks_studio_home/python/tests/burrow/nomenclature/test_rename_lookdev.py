import pytest

from smks_studio.flow.burrow.project.asset import MayaLookdevTask
from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask
from smks_studio.flow.burrow.project.asset.surfacing import SurfacingTask
from tests.fixtures.actions import run_add_task_action_for


@pytest.mark.parametrize("lookdev_type", [MayaLookdevTask, BlenderLookdevTask])
def test_rename_lookdev_to_shading(any_asset, lookdev_type):
    """
    Renaming Lookdev -> Shading
    """
    lookdev_type_name = lookdev_type.TYPENAME
    assert lookdev_type_name == "Shading"
    assert lookdev_type.TASK_SHORT_TYPE == "SHD"

    # Add that task
    run_add_task_action_for(any_asset, lookdev_type)

    # Test if the name is correct
    assert any_asset.get_task(lookdev_type_name).name() == lookdev_type_name


def test_rename_surfacing_to_texturing(any_asset):
    """
    Renaming Surfacing -> Texturing
    """
    type_name = SurfacingTask.TYPENAME
    assert type_name == "Texturing"
    assert SurfacingTask.TASK_SHORT_TYPE == "TEX"

    run_add_task_action_for(any_asset, SurfacingTask)
    assert any_asset.get_task(type_name).name() == type_name
