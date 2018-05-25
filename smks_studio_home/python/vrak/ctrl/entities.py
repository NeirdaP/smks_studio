'''


'''

raise Exception('OBSOLETE MODULE '+__name__)

_FACTORIES = None

def get_factories():
    global _FACTORIES
    
    if _FACTORIES is not None:
        return _FACTORIES
    
    from ..entities import vrak_entities  # Needed to register the entity types
    from ..entities import vray_plugins # Needed to register the entity types
    
    from ..entities.vrak_entities.factory import VRAKEntityFactory
    from ..entities.vray_plugins.factory import VrayPluginFactory
    
    _FACTORIES = (VRAKEntityFactory(), VrayPluginFactory())

    return _FACTORIES

def get_value_types():
    from ..entities import value_types
    return value_types.get_value_types()
        