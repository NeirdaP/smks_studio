from kabaret import flow

from smks_kabaret.flow import SmksObject

AssetRole = {
    "PRIMARY": {
        "turn_frames": 100
    },
    "SECONDARY": {
        "turn_frames": 8
    },
    "TERTIARY": {
        "turn_frames": 4
    }
}

tooltip = "Category of asset\n" \
          "Primary: used for characters or props that appear a lot on screen\n" \
          "Secondary: used for assets that are less exposed and secondary\n" \
          "Tertiary: used for assets that are in the background and need less details"


def create_asset_role(name, params):
    """PRIMARY -> class PrimaryAssetRole"""
    class_name = "{}AssetRole".format(name.capitalize())
    return type(class_name, (SmksObject,), params)


def generate_asset_role_settings():
    """
    Generate an AssetRoleSettings class by converting dict properties to flow objects
    """
    from smks_studio.utils.flow_utils import convert_to_flow_param

    props = {
        "ICON": "settings",
    }

    for role, settings in AssetRole.items():
        settings_as_flow = {k: convert_to_flow_param(v) for k, v in settings.items()}
        props[role] = flow.Child(create_asset_role(role, settings_as_flow))

    return type("AssetRoleSettings", (SmksObject,), props)


class AssetRoleValue(flow.values.ChoiceValue):

    def choices(self):
        return AssetRole.keys()
