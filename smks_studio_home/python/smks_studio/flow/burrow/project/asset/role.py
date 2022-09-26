from kabaret import flow

AssetRole = {
    "PRIMARY": 0,
    "SECONDARY": 1,
    "TERTIARY": 2
}


class AssetRoleValue(flow.values.ChoiceValue):

    def choices(self):
        return AssetRole.keys()
