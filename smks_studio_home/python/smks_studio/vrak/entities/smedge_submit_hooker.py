'''


    When the SmedgeSubmit entity runs, it executed a system command that submits a job to smedge.
    This job is a Maya Render job with a pre render mel command.
    This command needs to setup the scene so that the requested vrak entity is executed in the render.
    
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


def smedge_pre_render_cmd(stage_path, render_eid, smks_admin_path, smks_proj):
    print(50*'#\n')
    print('-----> HOOKING VRAK IN MAYA\'S ASS')

    import os
    os.environ['SMKS_PROJ'] = smks_proj
    import sys
    sys.path.insert(0, smks_admin_path)
    import auto_activate

    print(50*'#\n')

    'import slop.app.script_app as SA; '
    'app = SA.ScriptApp(\'VrakRender\', %r); '
    'app.cmds.vrak.execute(%r); '
