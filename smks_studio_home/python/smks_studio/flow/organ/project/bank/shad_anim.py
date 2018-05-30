'''



'''


# lib imports

import os

import kabaret.flow2 as flow

# kabaret.flow.objects imports

from ...action.maya_client_actions import MayaToolActionScript, SupaSaveClientAction

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.local_job import MayaLocalJob, Jobs, RunJobAction
from ...utils.python import get_call_script

import smks_studio.flow.organ.organ_procs.assets.maya as maya_module


def init_shad_anim(worker, log_filename, maya_settings, setup_scene, bksn_set_name, shad_anim_scene):
    import smks_studio.flow.organ.organ_procs.assets as assets_module

    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Initializing Shad Anim.')
    assets_module.init_shad_anim(
        maya_settings, setup_scene, bksn_set_name, shad_anim_scene, worker.message
    )

    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_shad_anim()

class InitShadAnimJob(MayaLocalJob):
    
#    param1 = flow.Param('Default Value')
#    param2 = flow.Param(True)
    
    _task_group = flow.Parent(2)
    
    def get_log_filename(self):
        shad_anim_path = self.get_shad_anim_scene()
        log_path = os.path.normpath(shad_anim_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        # do what you want to get the value of parameters:
        setup_scene = self.get_setup_scene()
        shad_anim_scene = self.get_shad_anim_scene()
        bksn_set_name = self.get_bksn_set_name()

        project = self.root().project()
        maya_settings = project.settings.maya.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_shad_anim, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            setup_scene=setup_scene,
            bksn_set_name=bksn_set_name,
            shad_anim_scene=shad_anim_scene,
        )
        return def_script+'\n'+call_script
    
    def get_setup_scene(self):
        return self._task_group.shad_anim.asset.setup.scene.get_valid_filename()

    def get_bksn_set_name(self):
        return self._task_group.shad_anim.asset.asset_config.bksn_set_name.get()

    def get_shad_anim_scene(self):
        return self._task_group.shad_anim.scene.filename.get()
    
    def on_validated_shad_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._task_group.shad_anim.scene.trigger_on_validate()
        
class SubmitInitializeAction(RunJobAction):
    
    def __init__(self, *args, **kwargs):
        super(SubmitInitializeAction, self).__init__(*args, **kwargs)

    def _configure_job(self, job, button):
        pass

    def get_buttons(self):
        return ['Confirm']

    def do_init_from_setup(self):
        self._parent.shad_anim.log.log('Initialize', 'Setup was updated and requested an Initialization.')
        self.run('any button')
        
class InitializeJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitShadAnimJob

    def _update_stats(self, message):
        message.set('No Statistic for shad anim init :/')

class InitializeGroup(flow.Object):

    ICON = 'job'

    shad_anim = flow.Parent()
    
    submit = flow.Child(SubmitInitializeAction)
    jobs = flow.Child(InitializeJobs)


 
def update_for_anim(worker, log_filename, maya_settings, shad_anim_scene, bksn_set_name, for_anim_scene):
    import smks_studio.flow.organ.organ_procs.assets as assets_module
    
    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Updating For Anim.')
    assets_module.update_for_anim(
        maya_settings, shad_anim_scene, bksn_set_name, for_anim_scene, worker.message
    )
    
    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_for_anim()


class UpdateForAnimJob(MayaLocalJob):
    
    _task_group = flow.Parent(2)
    
    def get_log_filename(self):
        for_anim_path = self.get_for_anim_scene()
        log_path = os.path.normpath(for_anim_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        shad_anim_scene = self.get_shad_anim_scene()
        for_anim_scene = self.get_for_anim_scene()
        bksn_set_name = self.get_bksn_set_name()
        
        project = self.root().project()
        maya_settings = project.settings.maya.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            update_for_anim, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            shad_anim_scene=shad_anim_scene,
            bksn_set_name=bksn_set_name,
            for_anim_scene=for_anim_scene,
        )
        return def_script+'\n'+call_script
    
    def get_shad_anim_scene(self):
        return self._task_group.shad_anim.scene.filename.get()
    
    def get_for_anim_scene(self):
        return self._task_group.shad_anim.for_anim_scene.filename.get()
    
    def get_bksn_set_name(self):
        return self._task_group.shad_anim.asset.asset_config.bksn_set_name.get()
    
    def on_validated_for_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._task_group.shad_anim.for_anim_scene.trigger_on_validate()


class SubmitUpdateForAnimAction(RunJobAction):
    
    def __init__(self, *args, **kwargs):
        super(SubmitUpdateForAnimAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def _configure_job(self, job, button):
        pass

    def submit_from_shad_anim(self):
        self.run('any button')

    def submit_from_setup(self):
        self.run('any button')
        
class UpdateForAnimJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return UpdateForAnimJob
    
    def _update_stats(self, message):
        message.set('No Statistics for UpdateForAnim :/')
        
class UpdateForAnimGroup(flow.Object):

    ICON = 'job'

    shad_anim = flow.Parent()

    submit = flow.Child(SubmitUpdateForAnimAction)
    jobs = flow.Child(UpdateForAnimJobs)




class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    update_for_anim = flow.Param(True).ui(editable=False)

class ForAnimScene(MayaTaskScene):

    def path_basename(self):
        '''Overridden to use 'for_anim' instead of task name 'shad_anim'.'''
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = 'for_anim'
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext 


#class MayaToolActionScript(flow.Action):
#    
#    def get_pyscript(self, func, *args, **kwargs):
#        def_script, call_script = get_call_script(
#            func,
#            [], None, None,
#            *args, 
#            **kwargs
#        )
#        return def_script+'\n'+call_script
#
#def supa_save(publish_action_oid, publish_message, also_validate):
#    if 0:
#        print('----GLOBALS')
#        for k, v in globals().iteritems():
#            print('\t%s=%r')%(k,v)
#        print('----LOCALS')
#        for k, v in locals().iteritems():
#            print('\t%s=%r')%(k,v)
#
#    global client, form, QtGui 
#
#    import maya.cmds #@UnresolvedImport
#    
#    try:
#        maya.cmds.file(save=True)
#    except Exception as err:
#        QtGui.QMessageBox.critical(
#            None, 'Supa Save',
#            'Something went wrong while saving:\n   %s\n\nPublish aborted.'%err
#        )
#        return
#    
#    publish_message_oid = publish_action_oid+'/publish_message'
#    validate_oid = publish_action_oid+'/validate'
#    with client.sync():
#        client.cmds.Projects.set_value(publish_message_oid, publish_message)
#        client.cmds.Projects.set_value(validate_oid, also_validate)
#        
#    with client.no_result():
#        #FIXME: shouldn't we check that the 'Publish' button is available in the action??
#        client.cmds.Projects.action_run(publish_action_oid, 'Publish')
#    
#class SupaSaveClientAction(MayaToolActionScript):
#    
#    _shad_anim = flow.Parent(2)
#    
#    publish_message = flow.Param('').editor('textarea', wrap=True, editable=True)
#    validate = flow.Param(True).editor('bool')
#    
#    def get_buttons(self):
#        self.message.set('Save you work!\nClick "Validate" to trigger pipeline actions.')
#        return ['Run', 'Close']
#        
#    def run(self, button):    
#        if button == 'Close':
#            print('CLOSE BUTTON, msg=%r, validate=%r' % (self.publish_message.get(), self.validate.get()))
#            return self.get_result(close=True)
#        
#        if button == 'Run':
#            publish_action = self._shad_anim.scene.publish
#            publish_action_oid = publish_action.oid()
#            publish_message = self.publish_message.get()
#            also_validate = self.validate.get()
#            pyscript = self.get_pyscript(supa_save, publish_action_oid, publish_message, also_validate)
#            return self.get_result(close=True, pyscript=pyscript)

def supa_check_shad_anim(message, status, bksn_set_name):

    log_lines = []
    log = lambda txt, l=log_lines: (l.append(txt) or 1) and message.set('\n'.join(l))
    set_step = lambda txt: (log('### '+txt) or 1) and status.set('WIP: '+txt)
    set_failed = lambda why: (log('#> Oops, Failed:\n'+str(why)) or 1) and status.set('RTK: '+str(why))
    set_success = lambda: (log('#> Success!') or 1) and status.set('DONE with success')

    set_step('Importing modules')
    try:
        import maya.cmds #@UnresolvedImport
    except:
        set_failed('Cannot run outside Maya :/')
        return

    try:
        import smks_studio.flow.organ.organ_procs.assets.maya
    except:
        set_failed('Cannot import smks_studio.flow.organ.organ_procs.maya module')
        return

    errors = []

    set_step('Checking Root Name')
    log('This is just not implemented yet...')

    set_step('Checking BKSN set')
    try:
        maya_module.assert_selection_set_exists('Setup:'+bksn_set_name, log)
    except Exception:
        errors.append('Missing or Bad BKSN selection set.')

    if errors:
        set_failed('\n'+'\n'.join(errors))
    else:
        set_success()
            
            
class CheckSceneClientAction(MayaToolActionScript):

    _shad_anim = flow.Parent(2)

    status = flow.Param('_').ui(editable=False)
    
    def get_buttons(self):
        self.message.set('Click the GO button to start the check.')
        return ['GO', 'Close']
    
    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)
        
        if button == 'GO':
            self.status.set('WIP')
            supa_check_shad_anim(self.message, self.status, self.get_bksn_set_name())
            return self.get_result(close=False)
    
    def get_bksn_set_name(self):
        return self._shad_anim.asset.asset_config.bksn_set_name.get()

class MayaContextTools(flow.Object):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    check_scene = flow.Child(CheckSceneClientAction)
    
class ShadAnim(AssetTask):

    scene = flow.Child(MayaTaskScene)

    tools = flow.Child(MayaContextTools).ui(hidden=True)
    
    initialize = flow.Child(InitializeGroup)
    on_validate_options = flow.Child(OnValidateParams)
    
    for_anim_scene = flow.Child(ForAnimScene)
    update_for_anim = flow.Child(UpdateForAnimGroup)
    
    log = flow.Child(EventLog).ui(hidden=True)
    
    def get_maya_context(self):
        return self.tools
            
    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.on_validate_options.update_for_anim.get():
                self.log.log('Validate Scene', 'Updating For Anim scene.')
                self.update_for_anim.submit.submit_from_shad_anim()
            else:
                self.log.log('Validate Scene', 'Configured to not update For Anim scene...')
        
        elif rvs_file == self.for_anim_scene:
            self.log.log('Validate For Anim Scene', 'Well done Jolly Jumper !')

        else:
            self.log.log('Validate Unknown Scene', 'Path='+rvs_file.filename.get())
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
