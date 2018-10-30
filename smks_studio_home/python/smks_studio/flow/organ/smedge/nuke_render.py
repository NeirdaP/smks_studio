
# lib imports
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .base_submit import BaseSmedgeSubmitter, PoolValue


class NukeSmedgeSubmit(BaseSmedgeSubmitter):

    _DEFAULT_POOL = 'NUKE'

    def __init__(self,):
        super(NukeSmedgeSubmit, self).__init__()

        self.script_path = None # must have the correct version in the path!
        self.version = None

        self.log_dir = None

        self.render_node_name = None
        self.first = None
        self.last = None

        self.notes = None
        self.pause = False
        self.pool_name = 'DefaultPool'
        self.priority = 10
        self.single_cpu = 0 # 0=one per engine 1= one per cpu
        self.packet_size = 30

        self.repo_write_path = None # must have the correct version in the path!
        self.image_extension = 'png'

    def get_job_name(self, 
            version='<Vxx>', 
            more_infos='', 
        ):        
        script_name = os.path.basename(self.script_path).split('=')[-1]
        return '%s %s %s (%s) %s' % (
            self.project_name, 
            script_name,
            self.render_node_name,
            version, 
            more_infos
        )

    def get_script_path_no_version(self):
        sd, sn = os.path.split(self.script_path)
        if '=' in sn:
            sn = sn.split('=',1)[-1]
        return os.path.join(sd, sn)

    def get_submit_cmds(self):
        submiter = self.SMEDGE_SUBMITER_PATH
        
        base_name = os.path.basename(self.script_path)
        job_name = '%s %s %s' % (self.project_name, base_name.split('=')[-1], self.version)
        
        import smks_studio
        nuke_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        
        import smks_studio.flow.organ.organ_procs.nuke.py_render
        nuke_py_render_path = smks_studio.flow.organ.organ_procs.nuke.py_render.get_main_script()
        
        from smks_studio.flow.organ.action.nuke import NukeEnv
        nuke_exe = NukeEnv.find_nuke_exe()
        
        cont = True # continue on error?
        nukex = True
        verbose = True
        disk_cache_path = "E:/temp/nuke_cache" # What is that hardcoded shit?!?! o.O
        out_filename = self.get_output_sequences()[0][1].split(' ', 1)[0]
        out_file_config_name = self.image_extension # tricky magic shit (extension must match a config name in smks_studio.flow.organ.organ_procs.nuke.py_render.out_config :/)
        
        script_cmd_args = [
            # we cannot use the current executable since it might be nuke or even maya:
            # BUT ! we have to use a python with compatible pyc file :/ so:
            r'I:\bin\Python26_Kabaret2\python.exe',
            
            nuke_py_render_path, 
            nuke_exe,
            self.script_path,
            self.render_node_name, 
            out_filename, 
            out_file_config_name, 
            '$(SubRange.Start)', # first
            '$(SubRange.End)',   # last
            repr(cont),
            repr(nukex), 
            repr(verbose), 
            disk_cache_path, 
            nuke_path,
        ]
        import pprint
        pprint.pprint(script_cmd_args)
        script_cmd = ' '.join(script_cmd_args)
        options = {
            'script_cmd' : script_cmd,  
            'job_name' : job_name,
            'pool': self.pool_name,
            'first': self.first,
            'last': self.last,
            'packet_size': self.packet_size,
            'paused_flag': self.pause and '-paused yes' or '',
        }

        cmd_str = (
            submiter+' script '
            '-type "Generic Script" '
            '-Command "%(script_cmd)s" '
            '-Name "%(job_name)s" '
            '-pool "%(pool)s" '
            '-priority 50 '
            '-usage limit -1 '
            '-range %(first)s-%(last)s '
            '-packetsize %(packet_size)s '
            ' % (paused_flag)s '
        ) % options

        return [cmd_str.split()]

    def get_output_sequences(self):
        script_name = os.path.basename(self.script_path).split('=')[-1]
        image_name = script_name.split('.', 1)[0]
        image_name += '_'+self.render_node_name
        seq_display = '%s/%s.#.%s [%s->%s]' % (
            self.repo_write_path,
            image_name, self.image_extension,
            self.first, self.last
        )
        ret = [(self.render_node_name, seq_display)]
        return ret


class SubmitVersion(flow.values.ChoiceValue):

    DEFAULT = '<New Version>'

    _settings = flow.Parent()

    def choices(self):
        print('--------- FETCH VERSION LIST ----------', self.oid())
        script = self._settings.get_script()
        versions = script.get_incremental_versions()
        next = script.get_next_version(versions) +' (Will be created)'
        return [next]+versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(SubmitVersion, self).get()
        choices = self.choices()
        if v not in choices:
            v = choices[0]
        return v
    
    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(SubmitVersion, self).set(value)

    def resolve_version(self):
        value = self.get()
        if value == self.DEFAULT:
            value = self.choices()[0]

        if '(' in value:
            return value.split('(',1)[0].strip()

        return value

class UpdateRenderNodeNamesAction(flow.Action):
    
    _render_node_name_value = flow.Parent()
    
    def needs_dialog(self):
        return False
    
    def run(self, button):
        self._render_node_name_value.update_name_list()
        return self.get_result(close=False, refresh=False)


class AddNukeNodeName(flow.Action):
    node_names = flow.Parent()
    node_name = flow.SessionParam('')

    CANCEL = 'Cancel'
    ADD = 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.ADD]

    def run(self, button):
        if button == self.ADD:
            v = self.node_name.get().strip()
            if v:
                self.node_names.add(v)
                self.node_names.touch()
        return self.get_result()


class NukeRenderNodeName(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _settings = flow.Parent()

    add_node_name = flow.Child(AddNukeNodeName)
    update = flow.Child(UpdateRenderNodeNamesAction)

    @classmethod
    def get_default(cls):
        return 'Out'

    def __init__(self, *args, **kwargs):
        super(NukeRenderNodeName, self).__init__(*args, **kwargs)
        self._choices = ['Out', 'Out_test']
         
    def choices(self):
        return self._choices 

    def update_name_list(self):
        self._settings.get_script()
        #TODO: inspect the script file to list the names...
        self._choices = ['Out', 'Out_1', 'Out_2']
        self.touch()


class ResetAction(flow.Action):

    _settings = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(ResetAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Confirm':
            self.message.set('Unconfirmed run...')
            return
        self._settings.reset()


class Abstract_NukeRenderSettings(flow.Object):

    def get_script(self):
        '''
        This must be implemented to let the "version" param read the already 
        existing version of the scene.
        ''' 
        raise NotImplementedError()

    def get_shot(self):
        '''
        This must be implemented by subclasses that want 
        the first and last param driven by the shot's montage
        child.
        '''
        return None

    def reset(self):
        shot = self.get_shot()
        if shot is not None:
            first = shot.montage.first.get()
            last = shot.montage.last.get()
        else:
            first = 1
            last = 99
        
        self.first.set(first)
        self.last.set(last)

        self.extension.set('png')
        self.render_node_name.set('OUT')
        self.pool.set('SUPA_ALL')
        self.priority.set(10)
        self.packet_size.set(5)
        self.pause.set(False)

        self.notes.set('')

    def update(self, other):
        self.version.set(other.get_version())
        self.first.set(other.first.get())
        self.last.set(other.last.get())
        self.extension.set(other.extension.get())
        self.render_node_name.set(other.render_node_name.get())
        self.pool.set(other.pool.get())
        self.priority.set(other.priority.get())
        self.packet_size.set(other.packet_size.get())
        self.pause.set(other.pause.get())

        self.notes.set(other.notes.get())

    def _get_cam_name_list(self):
        if not self.cam_names:
            return []
        return [ i.strip() for i in self.cam_names.get().split() if i.strip() ]

    def get_version(self):
        return self.version.resolve_version()

    def get_submitter(self, 
            project_name, project_python_path, script_path, 
            render_node_name,
            repo_write_path, log_dir, 
        ):
        submitter = NukeSmedgeSubmit()

        # from method args:

        submitter.project_name = project_name
        submitter.project_python_path = project_python_path

        submitter.script_path = script_path
        submitter.version = self.get_version()
        
        submitter.repo_write_path = repo_write_path

        submitter.log_dir = log_dir

        # from my params:

        submitter.first = self.first.get()
        submitter.last = self.last.get()

        submitter.render_node_name = render_node_name

        submitter.notes = self.notes.get()
        submitter.pause = self.pause.get()
        submitter.pool_name = self.pool.get()
        submitter.priority = self.priority.get()
        submitter.single_cpu = 0 # 0=one per engine 1= one per cpu
        submitter.packet_size = self.packet_size.get()

        submitter.image_extension = self.extension.get()

        return submitter

class NukeRenderSettings(Abstract_NukeRenderSettings):

    reset_all = flow.Child(ResetAction)
    
    version = flow.Param(SubmitVersion.DEFAULT, SubmitVersion)

    first = flow.Param(1)
    last = flow.Param(99)
    extension = flow.Param('png')
    render_node_name = flow.Param(
        NukeRenderNodeName.get_default(), NukeRenderNodeName
    ).ui(editor='choices')
    pool = flow.Param(NukeSmedgeSubmit.get_default_pool(), PoolValue)
    priority = flow.Param(10)
    packet_size = flow.Param(5)
    pause = flow.Param(False).ui(editor='bool')

    notes = flow.Param('')

class ReadOnlyNukeRenderSettings(Abstract_NukeRenderSettings):

    version = flow.Param().ui(editable=False)

    first = flow.Param(1).ui(editable=False)
    last = flow.Param(99).ui(editable=False)
    extension = flow.Param('png').ui(editable=False)
    render_node_name = flow.Param().ui(editable=False)
    pool = flow.Param().ui(editable=False)
    priority = flow.Param(10).ui(editable=False)
    packet_size = flow.Param(5).ui(editable=False)
    pause = flow.Param(False).ui(editor='bool').ui(editable=False)

    notes = flow.Param('').ui(editable=False)

    def get_version(self):
        return self.version.get()
