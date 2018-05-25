'''



'''

from .._base_factory import _BaseFactory

class VrayPluginFactory(_BaseFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(VrayPluginFactory, self).__init__('VRay')
