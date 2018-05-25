

_FACTORIES = None

def get_factories():
    global _FACTORIES
    
    if _FACTORIES is not None:
        return _FACTORIES
    
    from . import vrak_entities  # Needed to register the entity types
    from . import vray_plugins # Needed to register the entity types
    
    from .vrak_entities.factory import (
        VRAKShadNetFactory, VRAKShadersFactory, VRAKRenderFactory, VRAKToolsFactory, VRAKLightsFactory,
        VRAKEnvironmentFactory,  VRAKAlembicFactory, VRAKYetiFactory, VSLFactory
    )
    from .vray_plugins.factory import VrayPluginFactory
    
    _FACTORIES = (
        VRAKShadNetFactory(), VRAKShadersFactory(), VRAKRenderFactory(), VRAKToolsFactory(), VRAKLightsFactory(),
        VRAKEnvironmentFactory(), VrayPluginFactory(), VRAKAlembicFactory(), VRAKYetiFactory(), VSLFactory()
    )

    return _FACTORIES

def get_value_types():
    from . import value_types
    return value_types.get_value_types()
        