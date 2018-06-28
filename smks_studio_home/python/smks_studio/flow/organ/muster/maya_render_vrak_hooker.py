'''


    When the maya_render_config submits a vrak job, it executed a system command that submits a job to smedge.
    This job is a Maya Render job with a pre render mel command.
    This command needs to setup the scene so that the requested vrak entity is executed in the render. (postTranslatePythonScript)
    
    But...
    Smedge processes execute on the render farm machine, using the currently logged in user.
    So the python env needed to import vrak is not set.
    
    So...
    The pre-render command imports this as a root python module (setting the needed path in sys.path)
    The pre-render command then call smedge_pre_render_cmd() with the path of the stage file containing
    the id of the render entity to use.
    
    The smedge_pre_render_cmd() function is responsible to setup sys.path so that vrak can be loaded.
    This is UGLY as HELL.
    But smedge does not let you tune the environement of the process you run so we stick to this shitty
    solution until we find a dispatcher that is actually USABLE!
    

'''

import os

def _clean_path(path):
    return os.path.normpath(path).replace('\\', '/')

def get_muster_pre_render_cmd(stage_path, render_eid, project_name, project_python_path):
    hooker_path = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
    hooker_name = __name__.rsplit('.', 1)[-1]
    KABARET_HOME = os.environ['KABARET_HOME'] # this is set up by kabaret.install()
    import smks_studio # !! this import cannot be in module scope so we put it here
    SMKS_STUDIO_HOME = os.path.dirname(os.path.dirname(smks_studio.__file__)).replace('\\', '/')
    PROJECT_NAME = project_name
    PROJECT_PYTHON_PATH = project_python_path

    pre_render_cmd = (
        '"python \\"'
            'import sys; sys.path.insert(0, %r); '
            'import pprint; pprint.pprint(sys.path); '
            'import %s as hooker; '
            'hooker.vrak_pre_render_cmd(%r, %r, %r, %r, %r, %r); '
        '\\" "' % (
            _clean_path(hooker_path), hooker_name, _clean_path(stage_path), render_eid, 
            _clean_path(KABARET_HOME), SMKS_STUDIO_HOME, PROJECT_NAME,
            _clean_path(PROJECT_PYTHON_PATH)
        )
    )
    return pre_render_cmd

def vrak_pre_render_cmd(stage_path, render_eid, kabaret_home, smks_studio_home, project_name, project_python_path):
    print(10*'#\n')
    print('-----> HOOKING VRAK IN MAYA\'S ASS')

    import os
    os.environ['SMKS_PROJ'] = project_name
    os.environ['SMKS_PROJ_PYTHON_PATH'] = project_python_path

    import sys
    sys.path.insert(0, smks_studio_home)
    sys.path.insert(0, kabaret_home)

    print('Loading VRAK Script App with stage:', stage_path)

    # Import slop
    import slop.app.script_app
    
    # Import vrak and smks.vrak to build the SLOP_PLUGIN_PATH
    import vrak
    vrak_path = os.path.dirname(vrak.__file__)
    import smks_studio.vrak
    smks_vrak_path = os.path.dirname(smks_studio.vrak.__file__)
    os.environ['SLOP_PLUGIN_PATH'] = ';'.join((vrak_path, smks_vrak_path))
    
    # Reset the vrak scene (this is an ugly workaround...)
    import vrak.scene
    vrak.scene.reset()
    
    # Create the app: it will load vrak and smks.vrak plugin thanks to SLOP_PLUGIN_PATH
    app = slop.app.script_app.ScriptApp('VRAK for Organ', stage_to_open=stage_path)
    
    print(10*'#\n')
    print('Running VRAK Render install')
    # Execute the render we requested:
    app.cmds.item.execute(render_eid, [], exec_name='install')

    print(10*'#\n')
    print('VRAK Prepared.')
    print('')
    