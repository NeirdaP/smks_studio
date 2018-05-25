'''



'''

from .._base_factory import _BaseFactory
 

class VRAKShadNetFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKShadNetFactory, self).__init__('VRAK Shading Network')

class VRAKShadersFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKShadersFactory, self).__init__('VRAK Shaders')

class VRAKRenderFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKRenderFactory, self).__init__('VRAK Renders')

class VRAKToolsFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKToolsFactory, self).__init__('VRAK Tools')

class VRAKLightsFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKLightsFactory, self).__init__('VRAK Lights')

class VRAKEnvironmentFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKEnvironmentFactory, self).__init__('VRAK Environment')

class VRAKAlembicFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKAlembicFactory, self).__init__('VRAK Alembic')

class VRAKGizmoFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKGizmoFactory, self).__init__('VRAK Gizmos')

class VRAKYetiFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VRAKYetiFactory, self).__init__('VRAK Yeti')

class VSLFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VSLFactory, self).__init__('VSL')

