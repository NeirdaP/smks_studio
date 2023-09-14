from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked


class MayaPosingOutputAlembic(MayaAlembicBaked):
    TYPENAME = "PosingOutput"
    SET_SUFFIX = "_posing_output"

    def get_export_set_name(self):
        return self.get_asset().get_posing_output_set_name()
