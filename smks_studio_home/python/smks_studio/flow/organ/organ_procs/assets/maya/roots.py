 

from .ent import Ent
from . import namespace

ACTORS = Ent("|_ACTORS_")
PROPS = Ent("|_PROPS_")
DECORS = Ent("|_DECORS_")
CAM = Ent("|_CAM_")
LIGHTS = Ent("|_LIGHTS_")
LAYOUT = Ent("|_LAYOUT_")
DEFORMERS = Ent("|_DEFORMERS_")
_ROOTS = (
    ACTORS,
    PROPS,
    DECORS,
    CAM,
    LIGHTS,
    LAYOUT,
    DEFORMERS,
)


def get_type_root(type, create=True):
    '''
    Returns the Ent() of the group which must contains everything 
    related to the given type.
    
    It the type is not handled, the default group is returned: '''+LAYOUT+'''
    
    If create is True, the group will exist.
    '''
    root_name = Ent('|_%s_'%type.upper())
    if root_name not in _ROOTS:
        root_name = LAYOUT
        
    if not create:
        return root_name
    
    import maya.cmds #@UnresolvedImport
    if not maya.cmds.objExists(root_name):
        with namespace.context(':'):
            maya.cmds.group(name=root_name, world=True, empty=True)
            for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
                maya.cmds.setAttr(root_name+'.'+attr, lock=True)
    return root_name

