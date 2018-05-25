'''



'''

from slop.edk import EntityFactory

#from ..ctrl import scenes

from ..scene import Scene

class _BaseFactory(EntityFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self, name):
        super(_BaseFactory, self).__init__(name)
        
    def create(self, kind, eid, properties):
        scene = Scene.get()
        
        try:
            entity = scene.get_entity(eid)
        except scene.UnknownEntity:
            pass
        else:
            entity.forget()

        entity = super(_BaseFactory, self).create(kind, eid, properties)
        scene.add_entity(entity)
        return entity
    
