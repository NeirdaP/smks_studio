'''



'''

raise Exception('OBSOLETE MODULE '+__name__)

from ..scene import Scene

_SCENES = {}
_CURRENT_SCENE = None

def create(scene_id, set_current=True):
    global _SCENES
    global _CURRENT_SCENE
    
    if scene_id in _SCENES:
        raise ValueError('A scene %r already exists.')
    
    scene = Scene()
    
    _SCENES[scene_id] = scene
    
    if set_current:
        _CURRENT_SCENE = scene

def current():
    global _CURRENT_SCENE
    
    if _CURRENT_SCENE is None:
        raise Exception('No scene created.')
    
    return _CURRENT_SCENE

    
    