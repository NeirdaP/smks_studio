# lib imports
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .base_submit import BaseSmedgeSubmitter, PoolValue

class VrakSmedgeSubmit(BaseSmedgeSubmitter):

    def __init__(self,):
        super(VrakSmedgeSubmit, self).__init__()

        self.scene_path = None # must have the correct version in the path!
        self.version = None

        self.vrak_path = None
        self.vrak_render_eids = []
        
        self.log_dir = None

        self.cam_names = [] # empty list will use the scene current cam
        self.first = None
        self.last = None
        self.vrak_render_layer_name = 'VRAK'

        self.notes = None
        self.pause = False
        self.pool_name = 'DefaultPool'
        self.priority = 10
        self.single_cpu = 0 # 0=one per engine 1= one per cpu
        self.packet_size = 1

        self.repo_write_path = None # must have the correct version in the path!
        self.image_extension = 'exr'
        self.image_width = 100
        self.image_height = 100

    def get_scene_path_no_version(self):
        sd, sn = os.path.split(self.scene_path)
        if '=' in sn:
            sn = sn.split('=',1)[-1]
        return os.path.join(sd, sn)
    
    def get_rendered_scene_path(self):
        sd, sn = os.path.split(self.scene_path)
        if '=' in sn:
            sn = sn.split('=',1)[-1]
        return os.path.join(sd, self.version+'='+sn)
    
    def get_vrak_path_no_version(self):
        sd, sn = os.path.split(self.vrak_path)
        if '=' in sn:
            sn = sn.split('=',1)[-1]
        return os.path.join(sd, sn)

    def get_rendered_vrak_path(self):
        sd, sn = os.path.split(self.vrak_path)
        if '=' in sn:
            sn = sn.split('=',1)[-1]
        return os.path.join(sd, self.version+'='+sn)
        
    def get_renderer_submit_name(self):
        # we only support vray and 2015 (this is set up in our smedge init files)
        return 'vr4m2015'

    def get_job_name(self, 
            version='<Vxx>', 
            layer_name='<layer list>', 
            more_infos='', 
        ):
        cam_indic = '    %s'%'/!\\ NO_CAM /!\\'
        if self.cam_names:
            if len(self.cam_names) == 1:
                cam_indic = '    %s'%self.cam_names[0]
            else:
                comm = os.path.commonprefix(self.cam_names)
                l = len(comm)
                suffs = [ c[l:] for c in self.cam_names ]
                suffs = ', '.join([ i or 'Main' for i in suffs ])
                cam_indic = '    %s[%s]' % (comm, suffs)
        
        scene_name = os.path.basename(self.get_rendered_scene_path()).split('=')[-1]
        return '%s %s%s (%s) %s %s' % (
            self.project_name, 
            scene_name, cam_indic, 
            layer_name, 
            version, 
            more_infos
        )

    def _get_image_dirname_and_basename(self, cam_name, vrak_render_eid):
        dirname = self.repo_write_path
            
        basename = os.path.basename(self.get_rendered_scene_path()).split('=',1)[-1]
        basename = basename.rsplit('.', 1)[0]
        basename += '-Render_'+vrak_render_eid.rsplit('/',1)[-1]
        
        dirname += '/%s=%s' % (
            self.version, basename
        )
        return dirname, basename

    def _get_image_filename(self, cam_name, vrak_render_eid, for_display=True):
        dirname, basename = self._get_image_dirname_and_basename(cam_name, vrak_render_eid)

        if self.vrak_render_layer_name:
            basename += '_'+self.vrak_render_layer_name

        if for_display:
            basename = '%s.#.%s [%s->%s]' % (basename, self.image_extension, self.first, self.last)

        return '/'.join((dirname, basename))

    def _get_vrak_cmd_extra(self, cam_name, vrak_render_eid):
        extra = []
        
        extra += ['-rl', self.vrak_render_layer_name]
        
        idir, iname = self._get_image_dirname_and_basename(cam_name, vrak_render_eid)
        extra += ['-im', idir+'/'+iname]
        
        extra += ['-of', self.image_extension]
        if self.image_width > 0:
            extra += ['-x', '%s'%self.image_width]
        if self.image_height > 0:
            extra += ['-y', '%s'%self.image_height]
        if cam_name:
            extra += ['-cam', cam_name]

        from . import maya_render_vrak_hooker
        pre_render_cmd = maya_render_vrak_hooker.get_smedge_pre_render_cmd(
            self.get_rendered_vrak_path(), vrak_render_eid, self.project_name, self.project_python_path,
        )
        extra += ['-preRender "'+pre_render_cmd+'" ']

        return extra    

    def get_submit_cmds(self):
        return self.get_vrak_submit_cmds()
    
    def get_vrak_submit_cmds(self):
        cmds = []
        
        submiter = self.SMEDGE_SUBMITER_PATH
        frames = '%s-%s' % (self.first, self.last)

        for cam_name in self.cam_names or [None]:
            
            for render_eid in self.vrak_render_eids:
                cmd = [submiter]
                cmd += ['script']
                cmd += ['-type', self.get_renderer_submit_name()]
                #cmd += ['-executable', self.version.exec_path]
                cmd += [
                    '-name', '%s'%self.get_job_name(
                        self.version, 
                        'VRAK: '+render_eid,
                    )
                ]
                cmd += ['-scene', self.get_rendered_scene_path()]
                if self.notes:
                    cmd += ['-note', '%s'%self.notes]
                if self.pause:
                    cmd += ['-paused', 'yes']
                cmd += ['-pool', self.pool_name]
                cmd += ['-priority', '%s'%self.priority]
                cmd += ['-cpus', '%s' % (self.single_cpu and 1 or 0)]
    #            cmd += ['-project', self.get_project_path()]
                cmd += ['-range', '%s'%frames]
                cmd += ['-packetsize', '%s'%self.packet_size]
                
                extra = self._get_vrak_cmd_extra(cam_name, render_eid)
                
                cmd += ['-extra', '"%s"'%' '.join(extra)]#.replace('"', '\\\\"')]
                cmd += ['-DetectErrors', '0']
                cmd += ['-CheckReturnValue', '0']
                cmd += ['-OutputPath', self.log_dir]
                    
                cmds.append(cmd)
        return cmds

    def get_output_sequences(self):
        ret = []
        for cam_name in self.cam_names or [None]:
            for render_eid in self.vrak_render_eids:
                ret.append(
                    (
                        render_eid.rsplit('/', 1)[-1],
                        self._get_image_filename(cam_name, render_eid, for_display=True)
                    )
                )
        return ret
    
class SubmitVersion(flow.values.ChoiceValue):

    DEFAULT = '<New Version>'

    _settings = flow.Parent()

    def choices(self):
        print('--------- FETCH VERSION LIST ----------', self.oid())
        scene = self._settings.get_scene()
        versions = scene.get_incremental_versions()
        next = scene.get_next_version(versions)+' (Will be created)'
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

class SaveDefaultChoicesAction(flow.Action):
    
    _value = flow.Parent()
    
    def get_buttons(self):
        self.message.set('Save current selected items as permanent choices ?\n(Unchecked items will be lost!)')
        return ['Yes']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        value = self._value.get()
        saved = ' '.join(sorted(set(value)))
        self._value.defaults.set(saved)
        self.message.set('List saved !')
        self._value.touch()


class AddEidAction(flow.Action):
    eids = flow.Parent()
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
            if v and v not in self.eids.get():
                self.eids.add(v)
                self.eids.touch()
        return self.get_result()


class VrakRenderEids(flow.values.MultiChoiceValue):

    STRICT_CHOICES = False

    defaults = flow.Param('')
    add_eid = flow.Child(AddEidAction)
    save_list = flow.Child(SaveDefaultChoicesAction)
    
    @classmethod
    def get_default(cls):
        return ['Renderers/RGB']

    def choices(self):
        try:
            return [ i.strip() for i in self.defaults.get().split(' ') ]
        except:
            return ['Error in choice list !']

    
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
    
    def run_from_pipe(self):
        self.run('Confirm')


class ImageSettings(flow.Object):

    frame_rate = flow.Param(25)
    width = flow.Param(1920)
    height = flow.Param(1080)
    padding = flow.Param(4)
    pixel_aspect_ratio = flow.Param(1.0)

    def reset(self):
        project_settings = self.root().project().admin.default_settings.image
        self.update(project_settings)

    def update(self, other):
        self.frame_rate.set(other.frame_rate.get())
        self.width.set(other.width.get())
        self.height.set(other.height.get())
        self.padding.set(other.padding.get())
        self.pixel_aspect_ratio.set(other.pixel_aspect_ratio.get())


class ReadOnlyImageSettings(flow.Object):

    frame_rate = flow.Param(25).ui(editable=False)
    width = flow.Param(1920).ui(editable=False)
    height = flow.Param(1080).ui(editable=False)
    padding = flow.Param(4).ui(editable=False)
    pixel_aspect_ratio = flow.Param(1.0).ui(editable=False)

    def reset(self):
        raise TypeError('ReadOnlyImageSettings cannot reset.')

    def update(self, other):
        self.frame_rate.set(other.frame_rate.get())
        self.width.set(other.width.get())
        self.height.set(other.height.get())
        self.padding.set(other.padding.get())
        self.pixel_aspect_ratio.set(other.pixel_aspect_ratio.get())

class Abstract_MayaRenderSettings(flow.Object):

    def get_scene(self):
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

    def get_render_folders(self):
        '''
        Must return a list of reversion_file.ReversionFolder that will be scanned
        to guess the next render version
        '''
        raise NotImplementedError()
    
    def reset(self):
        self.image_settings.reset()

        shot = self.get_shot()
        if shot is not None:
            first = shot.montage.first.get()
            last = shot.montage.last.get()
            cam_names = ' '.join(shot.casting.get_render_camera_names())
        else:
            first = 1
            last = 99
            cam_names = 'AnimBake:CAM'
        
        self.cam_names.set(cam_names)
        self.first.set(first)
        self.last.set(last)

        self.extension.set('exr')
        self.vrak_render_eids.set(['Renderers/RGB'])
        self.pool.set('SUPA_ALL')
        self.priority.set(10)
        self.packet_size.set(5)
        self.pause.set(False)

        self.notes.set('')

    def update(self, other):
        self.version.set(other.get_version())
        self.image_settings.update(other.image_settings)
        self.cam_names.set(other.cam_names.get())
        self.first.set(other.first.get())
        self.last.set(other.last.get())
        self.extension.set(other.extension.get())
        self.vrak_render_eids.set(other.vrak_render_eids.get())
        self.pool.set(other.pool.get())
        self.priority.set(other.priority.get())
        self.packet_size.set(other.packet_size.get())
        self.pause.set(other.pause.get())

        self.notes.set(other.notes.get())

    # def to_dict(self):
    #     return dict(
    #         version=self.version.resolve_version(),
    #         image_settings=self.image_settings.to_dict(),
    #         cam_names=self.cam_names.get(),
    #         first=self.first.get(),
    #         last=self.last.get(),
    #         extension=self.extension.get(),
    #         vrak_render_eids=self.vrak_render_eids.get(),
    #         pool=self.pool.get(),
    #         priority=self.priority.get(),
    #         packet_size=self.packet_size.get(),
    #         pause=self.pause.get(),
    #         notes=self.notes.get(),
    #     )

    def _get_cam_name_list(self):
        if not self.cam_names:
            return []
        return [ i.strip() for i in self.cam_names.get().split() if i.strip() ]

    def get_version(self):
        return self.version.resolve_version()

    def get_submitter(self, 
            project_name, project_python_path, scene_path, 
            vrak_path,
            repo_write_path, log_dir, 
        ):
        submitter = VrakSmedgeSubmit()

        # from method args:

        submitter.project_name = project_name
        submitter.project_python_path = project_python_path

        submitter.scene_path = scene_path
        submitter.version = self.get_version()

        submitter.vrak_path = vrak_path
        
        submitter.repo_write_path = repo_write_path

        submitter.log_dir = log_dir

        # from my params:

        submitter.cam_names = self._get_cam_name_list()
        submitter.first = self.first.get()
        submitter.last = self.last.get()

        render_eids = self.vrak_render_eids.get()
        if isinstance(render_eids, basestring):
            render_eids = [render_eids]
        submitter.vrak_render_eids = render_eids

        submitter.notes = self.notes.get()
        submitter.pause = self.pause.get()
        submitter.pool_name = self.pool.get()
        submitter.priority = self.priority.get()
        submitter.single_cpu = 0 # 0=one per engine 1= one per cpu
        submitter.packet_size = self.packet_size.get()

        submitter.image_extension = self.extension.get()
        submitter.image_width = self.image_settings.width.get()
        submitter.image_height = self.image_settings.height.get()

        return submitter

class MayaRenderSettings(Abstract_MayaRenderSettings):

    reset_all = flow.Child(ResetAction)
    
    version = flow.Param(SubmitVersion.DEFAULT, SubmitVersion)

    image_settings = flow.Child(ImageSettings)

    cam_names = flow.Param('')
    first = flow.Param(1)
    last = flow.Param(99)
    extension = flow.Param('exr')
    vrak_render_eids = flow.Param(
        [], VrakRenderEids
    ).ui(editor='multichoice')
    pool = flow.Param(PoolValue.get_default(), PoolValue)
    priority = flow.Param(10)
    packet_size = flow.Param(5)
    pause = flow.Param(False).ui(editor='bool')

    notes = flow.Param('')

class ReadOnlyMayaRenderSettings(Abstract_MayaRenderSettings):

    version = flow.Param().ui(editable=False)

    image_settings = flow.Child(ReadOnlyImageSettings)

    cam_names = flow.Param('').ui(editable=False)
    first = flow.Param(1).ui(editable=False)
    last = flow.Param(99).ui(editable=False)
    extension = flow.Param('exr').ui(editable=False)
    vrak_render_eids = flow.Param().ui(editable=False)
    pool = flow.Param().ui(editable=False)
    priority = flow.Param(10).ui(editable=False)
    packet_size = flow.Param(5).ui(editable=False)
    pause = flow.Param(False).ui(editor='bool').ui(editable=False)

    notes = flow.Param('').ui(editable=False)

    def get_version(self):
        return self.version.get()
