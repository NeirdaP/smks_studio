from kabaret import flow
from smks_studio.flow.burrow.project import BurrowProject
from . import project
from . exception import AssetNotFoundException


def get_asset(kabaret_project, asset_name):
    """

    Args:
        kabaret_project (str | smks_studio.flow.burrow.project.BurrowProject): project of the asset
        asset_name (str): name of the asset

    Returns:
        (smks_studio.flow.burrow.project.asset.Asset): asset object

    """
    if not type(kabaret_project) is BurrowProject:
        kabaret_project = project.get_project(kabaret_project)
    try:
        return kabaret_project.assets.get_mapped(asset_name)
    except flow.MappedNameError:
        raise AssetNotFoundException(f"Asset '{asset_name}' was not found in project {kabaret_project.name()}")


def get_all_assets(kabaret_project):
    """
    Args:
        kabaret_project:
    Returns:
    """


def get_asset_type(asset):
    """

    Args:
        asset (smks_studio.flow.burrow.project.asset.Asset): asset object

    Returns:

    """
    pass