from vrak.entities._base_factory import _BaseFactory

from smks_studio.vrak.import_from_project import get_project_name, import_from_project


class SmksVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        super(SmksVrakEntityFactory, self).__init__('SMKS')


class TDVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_shaders_factory
        install_shaders_factory(self)
        super(TDVrakEntityFactory, self).__init__("TD Shaders")


class TDShadnetVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_shadnet_factory
        install_shadnet_factory(self)
        super(TDShadnetVrakEntityFactory, self).__init__("TD Shadnet")


class TDBDSShadnetVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_bds_shadnet_factory
        install_bds_shadnet_factory(self)
        super(TDBDSShadnetVrakEntityFactory, self).__init__("TD BDS Shadnet")


class TDUtilsVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_utils_factory
        install_utils_factory(self)
        super(TDUtilsVrakEntityFactory, self).__init__("TD Utils")


class TDTweakVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_tweak_factory
        install_tweak_factory(self)
        super(TDTweakVrakEntityFactory, self).__init__("TD Tweak")


class TDLightVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = []

    def __init__(self):
        from ..td import install_lights_factory
        install_lights_factory(self)
        super(TDLightVrakEntityFactory, self).__init__("TD Light")


class ProjectVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = [] # mandatory to not share the list with other EntityFactory subclasses!

    def __init__(self):
        import logging
        self.project_name = get_project_name()
        
        module_name = 'project_vrak_entity_factories'
        try:
            project_vrak_entity_factories = import_from_project(
                module_name, do_reload=True, raise_on_fail=True
            )
        except ImportError:
            logging.getLogger('kabaret.organ.vrak').warning('could not import %r module' % (module_name,))
        else:
            # This function should call my register() method with entity classes to support
            project_vrak_entity_factories.load_factories(self)
            
        # /!\ we must init base class AFTER registering the types!
        super(ProjectVrakEntityFactory, self).__init__(self.project_name)
