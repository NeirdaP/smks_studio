from . import factories


def get_factories():
    # project_factory = factories.ProjectVrakEntityFactory()

    smks_factory = factories.SmksVrakEntityFactory()
    td_factory = factories.TDVrakEntityFactory()
    td_shadnet_factory = factories.TDShadnetVrakEntityFactory()
    td_bds_factory = factories.TDBDSShadnetVrakEntityFactory()
    td_utils_factory = factories.TDUtilsVrakEntityFactory()
    td_overrides_factory = factories.TDTweakVrakEntityFactory()
    td_lights_factory = factories.TDLightVrakEntityFactory()

    return [smks_factory, td_factory, td_shadnet_factory, td_bds_factory,
            td_utils_factory, td_overrides_factory, td_lights_factory]
