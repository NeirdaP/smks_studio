import os

from kabaret import flow

from .edit_action import EditAction



class StaxEdit(EditAction):

    ICON = 'stax'

    EDITOR_NAME = 'Stax'

    _entity = flow.Parent()

    def get_env_namespace(self):
        # Use the default blender env for Stax:
        namespace = ('Blender', 'Default')
        return namespace

    def allow_context(self, context):
        # overridden to allow the action even though self._get_edited_path() returns nothing
        return True

    def _get_edited_object(self):
        return self._entity

    def get_environment_dict(self, button, for_rendering=False):
        from smks_studio.flow.common.dcc_scripts.blender import blender_scripts

        import sys
        import socket  # socket is imported from native Lib

        env = super(StaxEdit, self).get_environment_dict(button, for_rendering)

        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__))).lower() # Hahaa ^o^
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path).lower()
        ]

        env["PYTHONPATH"] = ';'.join(PYTHONPATH)
        
        if 'PYTHONHASHSEED' not in env:
            # Blender won't startup w/o a value for this (in an empty env):
            # (Fatal Python error: _Py_HashRandomization_Init: failed to get random numbers to initialize Python)
            env["PYTHONHASHSEED"] = "909"

        env["BLENDER_USER_SCRIPTS"] = os.path.dirname(blender_scripts.__file__)
        env['STAX_REPO_PATH'] = 'C:/DEV/stax'
        #env['PYTHONPATH'] = 'C:/DEV/stax/python'

        env['KABARET_CONTEXT_OID'] = self._entity.oid()
        # env['STAX_LINKER_PATH'] = 
        if 0:
            print('---STAX ENV START')
            for k, v in sorted(env.items()):
                print('\t%s=%r'%(k,v))
            print('---STAX ENV END')
        return env

    def _get_context_node(self, button):
        return None
        # try:
        #     object = self._get_edited_object()
        #     return object.get_context_node()
        # except:
        #     return None

    def _get_command_args(self, button):
        exe = self._get_executable(button)

        args = [exe]
        args += ["--app-template", 'stax']

        return args



