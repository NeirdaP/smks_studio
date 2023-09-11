from kabaret import flow
from smks_kabaret.flow import SmksObject


class AssetRoleSettings(SmksObject):
    turn_frames_count = flow.Param(0)


class AssetSettingsByRole(SmksObject):
    """
    Category of asset
    Primary: used for characters or props that appear a lot on screen
    Secondary: used for assets that are less exposed and secondary
    Tertiary: used for assets that are in the background and need less details
    """

    primary = flow.Child(AssetRoleSettings.with_default_values(turn_frames_count=250)).ui(
        expanded=True, tooltip="Primary: used for characters or props that appear a lot on screen"
    )
    secondary = flow.Child(AssetRoleSettings.with_default_values(turn_frames_count=100)).ui(
        expanded=True, tooltip="Secondary: used for assets that are less exposed and secondary"
    )
    tertiary = flow.Child(AssetRoleSettings.with_default_values(turn_frames_count=50)).ui(
        expanded=True, tooltip="Tertiary: used for assets that are in the background and need less details"
    )


class AssetRoleValue(flow.values.ChoiceValue):
    _parent = flow.Parent()

    def choices(self):
        return ["primary", "secondary", "tertiary"]

    def get_role_settings(self):
        """
        :rtype: AssetRoleSettings
        """
        # from smks_kabaret.utils import find_attr_in_parents
        # get_settings = find_attr_in_parents(self._parent, "get_settings")
        settings = self.root().project().settings
        asset_settings = settings.find_child_of_type(AssetSettingsByRole)
        return getattr(asset_settings, self.get().lower())

    def get(self):
        return super().get() or self.choices()[0]
