from kabaret import flow

from smks_kabaret.flow import SmksObject

AssetRoleSettings = {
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


class AssetRoleValue(flow.values.ChoiceValue):

    def choices(self):
        return AssetRoleSettings.keys()
