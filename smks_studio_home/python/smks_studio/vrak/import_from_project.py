'''

    Utility to import python module from the current SMKS project
'''

import sys, os

def get_project_name():
    '''
    Uses the SMKS_PROJ env var. 
    It must be set in order to load project's plugins
    '''
    return os.environ['SMKS_PROJ']
    
def import_from_project(module_name, do_reload=True, raise_on_fail=False):
    try:
        from importlib import reload
    except ImportError:
        from imp import reload

    project_python_path = os.environ.get('SMKS_PROJ_PYTHON_PATH')
    if project_python_path and project_python_path not in sys.path:
        sys.path.insert(0, project_python_path)
    
    try:
        # import project_vrak_entity_factories
        module = __import__(module_name)
    except ImportError:
        if raise_on_fail:
            raise
        return None
    else:
        if do_reload:
            reload(module)

    return module
