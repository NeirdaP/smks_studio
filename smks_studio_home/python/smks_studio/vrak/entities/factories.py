'''

'''
import sys

from vrak.entities._base_factory import _BaseFactory

#import smks.named.project

from smks_studio.vrak.import_from_project import get_project_name, import_from_project

class SmksVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = [] # mandatory to not share the list with other EntityFactory subclasses!

    def __init__(self):
        super(SmksVrakEntityFactory, self).__init__('SMKS')

class ProjectVrakEntityFactory(_BaseFactory):
    _KNOWN_TYPES = [] # mandatory to not share the list with other EntityFactory subclasses!

    def __init__(self):
#        self.named_project = smks.named.project.Project.from_env()
#        
#        self.project_vrak_entity_file = self.named_project / 'System' / 'Admin' / 'Tools'
#        if self.project_vrak_entity_file.path not in sys.path:
#            sys.path.insert(0, self.project_vrak_entity_file.path)
        self.project_name = get_project_name()
        
        module_name = 'project_vrak_entity_factories'
        try:
            project_vrak_entity_factories = import_from_project(
                module_name, do_reload=True, raise_on_fail=True
            )
        except ImportError:
            print('Warning: smks.vrak: could not import %r module' % (module_name,))
        else:
            # This function should call my register() method with entity classes to support
            project_vrak_entity_factories.load_factories(self)
                        
#        try:
#            import project_vrak_entity_factories
#        except ImportError:
#            print 'Warning: smks.vrak.entities: could not import "project_vrak_entity_factories" module'
#        else:
#            reload(project_vrak_entity_factories)
#            # This function should call my register() method with entity classes to support
#            project_vrak_entity_factories.load_factories(self)
            
        # /!\ we must init base class AFTER registering the types!
        super(ProjectVrakEntityFactory, self).__init__(self.project_name)
        
    
        