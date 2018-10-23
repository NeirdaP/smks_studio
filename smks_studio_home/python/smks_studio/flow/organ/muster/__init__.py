# lib imports
import sys
import os
import subprocess
import getpass
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.organ.action.maya import MayaEnv2015

from ..organ_procs import utils

from ..event_log import EventLog


class TestConnectAction(flow.Action):
    
    _muster = flow.Parent(2)

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()
        
    def get_buttons(self):
        self.message.set('')
        return ['Test']

    def needs_dialog(self):
        return True
        
    def run(self, button):
        if button != 'Test':
            self.message.set('What button is that?!?')
            return
        session = self._muster.get_session()
        if session is None:
            self.message.set('No session opened :/\nPlease see the log...')
        else:
            self.message.set('Connection successful!')
        return self.get_result(close=False)

class OverridPasswordAction(flow.Action):
    
    _v = flow.Parent()
    
    new_password = flow.Param('')
    
    def get_buttons(self):
        self.message.set('Enter the password you want to use.')
        return ['Use Password']

    def needs_dialog(self):
        return True

    def run(self, button):
        password = self.new_password.get().strip()
        self._v.set_use_overridden(password)
        self.new_password.set('')
        
class UseDefaultPasswordAction(flow.Action):
    
    _v = flow.Parent()
        
    def get_buttons(self):
        self.message.set('Remove any overridden password ?')
        return ['Confirm ?']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        if button != 'Confirm ?':
            return
        self._v.set_use_default()
        
class PasswordInfoValue(flow.values.Value):
    
    use_default = flow.Child(UseDefaultPasswordAction)
    override_password = flow.Child(OverridPasswordAction)
    
    def get_password_file_path(self):
        return os.path.join(os.environ['USERPROFILE'], 'smks_muster_auth')
    
    def set_use_default(self):
        password_file_path = self.get_password_file_path()
        if os.path.exists(password_file_path):
            os.unlink(password_file_path)
        self.update_value()
    
    def set_use_overridden(self, password):
        with open(self.get_password_file_path(), 'w') as fh:
            fh.write(password)
        self.update_value()
        
    def update_value(self):
        password_file_path = self.get_password_file_path()
        if os.path.exists(password_file_path):
            self.set('Using Overridden Password')
        else:
            self.set('Using Default Password')
    
    def get_password(self):
        path = self.get_password_file_path()
        if os.path.exists(path):
            with open(self.get_password_file_path(), 'r') as fh:
                p = fh.read().strip()
        else:
            p = 'supamonk09,'
        return p
    
class MusterConfig(flow.Object):
    
    password_mode = flow.Param('Using Default', PasswordInfoValue).ui(editable=False)
    server_address = flow.Param('supafarm01').ui(editable=False)
    server_port = flow.Param(9881).ui(editable=False)
    install_path = flow.Computed()
    sdk_path = flow.Computed()

    test_connection = flow.Child(TestConnectAction)
    
    def get_console_exe(self):
        return os.path.join(self.install_path.get(), 'Console.exe')
    
    def compute_child_value(self, child_value):
        if child_value is self.install_path:
            self.install_path.set(r'I:\bin\MUSTER9\Muster9.0.5')
        elif child_value is self.sdk_path:
            self.sdk_path.set(r'I:\bin\MUSTER9\Muster-9.0.5-sdk-x64\libs\win64\python27')
        else:
            super(MusterConfig, self).compute_child_value(child_value)

    def get_user_and_password(self):
        return str(getpass.getuser()), str(self.password_mode.get_password())
      
class Log(EventLog):
    
    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

class OpenMusterConsoleAction(flow.Action):
    
    ICON = 'muster8'
    
    _muster = flow.Parent()
    
    def __init__(self, *args, **kwargs):
        super(OpenMusterConsoleAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        config = self._muster.config
        username, password = config.get_user_and_password()
        cmd = [config.get_console_exe()]
        cmd += ['-connect'] 
        cmd += ['-server', config.server_address.get()]
        cmd += ['-user', username, '-pass', password]
        subprocess.Popen(cmd)
        
class Muster(flow.Object):

    # From the doc https://www.vvertex.com/wiki/doku.php?id=muster:8.0:classes_reference
    MERR_STATUS_DISCONNECTED = 0
    MERR_STATUS_UNAUTHENTICATED = 1
    MERR_STATUS_OK = 2
    MERR_STATUS_CONNECTED = 3
    MERR_STATUS_FAILED = 4
    
    MERR_ERR_OK = 0
    MERR_ERR_INSUFFICIENT_USER_RIGHTS = 1
    MERR_ERR_FAILED = 2
    MERR_ERR_AUTHENTICATION_FAILED = 3

    open_console = flow.Child(OpenMusterConsoleAction)
    config = flow.Child(MusterConfig)
    log = flow.Child(Log)
    
    def __init__(self, *args, **kwargs):
        super(Muster, self).__init__(*args, **kwargs)
        self._MClientAPI = None
        self._MTemplateAPI = None
        
    def _log(self, event_name, details):
        self.log.add_entry(event_name, details)
    
    def fetch_pools(self):
        self._log('Fetching Pools', 'not yet implemented, returning static list')
        return ['SUPA_ALL', 'NUKE']
    
    def log_error(self, context_description, err_description):
        self._log('Error', context_description+': '+err_description)
            
    def submit_error(self, scene_oid, err_description):
        self._log('Error', 'Could not submit job for %s: %s' % (scene_oid, err_description))
        
    def _configure(self):
        #print('>>>> CONFIGURE')
        self._log('Configure', 'Configuring MUSTER environment.')
        
        install_path = str(self.config.install_path.get())
        os.environ['MUSTER'] = install_path
        os.environ['MUSTER9'] = install_path
        
        PATH = os.environ.get('PATH', '').split(';')
        sdk_path = str(self.config.sdk_path.get())
        if install_path not in PATH:
            PATH.append(install_path)
        if sdk_path not in PATH:
            PATH.append(sdk_path)
        os.environ['PATH'] = ';'.join(PATH)

        if sdk_path not in sys.path:
            sys.path.append(sdk_path)


        #print('>>>> CLIENT API')
        import MClientAPI #@UnresolvedImport
        self._MClientAPI = MClientAPI
        #print('>>>> CLIENT API:'), self._MClientAPI
        
        #print('>>>> TEMPLATE API')
        import MTemplateAPI #@UnresolvedImport
        self._MTemplateAPI = MTemplateAPI
        #print('>>>> TEMPLATE API:'), self._MTemplateAPI

        self._log('Configure', 'Initializing Libraries')

        #print('INIT')
        err = self._MClientAPI.InitializeLibrary("")
        if err.getErrorCode() != 0:
            self.log_error('Initializing Libraries', err.getDescription())
            self._MClientAPI = None
            self._MTemplateAPI = None
        #print('OK')
        
    def get_session(self):
        if self._MClientAPI is None:
            self._configure()
        
        #print('SESSION ?')
        self._log('Connecting', 'creating session')
        session = self._MClientAPI.InitializeSession()
        #print('SESSION :'), session
        
        address = str(self.config.server_address.get())
        port = int(self.config.server_port.get())
        
        #print('CONNECT ?')
        self._log('Connecting', 'to %s:%i' % (address, port))
        err = self._MClientAPI.Connect(session, address, port)
        if err.getErrorCode() != 0:
            self.log_error('Connecting', err.getDescription())
            return None
        #print('CONNECTED...')
        
        #print('AUTH ?')
        username, password = self.config.get_user_and_password()
        self._log('Autenticating', 'as '+username)
        err = self._MClientAPI.Authenticate(session, username, password)
        if err.getErrorCode() != 0:
            self.log_error('Autenticating', err.getDescription())
            return None
        #print('AUTH...')
        #print(session)
        return session

    def test(self):
        session = self.get_session()
        logging.getLogger('kabaret.smks_studio.muster').info("Retrieving jobs...")
        jobs = self._MClientAPI.MJobs()
        err = self._MClientAPI.GetJobs(session,0,jobs, False)
        if err.getErrorCode() != 0:
            logging.getLogger('kabaret.smks_studio.muster').error('ABORT: ' + err.getDescription())
            return
        
        logging.getLogger('kabaret.smks_studio.muster').info(str(len(jobs)) + " jobs retrieved")
        for job in jobs:
            if job.getJobType() == job.kJobTypeFolder:
                parentId = job.getParentId()
                logging.getLogger('kabaret.smks_studio.muster').debug(str(parentId))
                parentJob = self._MClientAPI.MJob()
                err = self._MClientAPI.GetJob(session, parentJob, parentId)
                if err.getErrorCode() != 0:
                    logging.getLogger('kabaret.smks_studio.muster').info(job.getName())
                else:
                    logging.getLogger('kabaret.smks_studio.muster').info(parentJob.getName() + ' -> ' + job.getName())
    
    def _get_folder_path(self, session, folder_job):
        path = folder_job.getName()
        parentId = folder_job.getParentId()
        if parentId == -1:
            return [path]
        parentJob = self._MClientAPI.MJob()
        err = self._MClientAPI.GetJob(session, parentJob, parentId)
        if err.getErrorCode() != 0:
            self.log_error('Getting folder_job path', err.getDescription())
            self._MClientAPI.Disconnect(session)
            raise Exception(err.getDescription())
        return self._get_folder_path(session, parentJob) + [path]

    def _get_folders(self, session):
        _jobs = self._MClientAPI.MJobs()
        err = self._MClientAPI.GetJobs(session, 0, _jobs, False)

        if err.getErrorCode() != 0:
            self.log_error('Listing Folders', err.getDescription())
            self._MClientAPI.Disconnect(session)
            raise Exception(err.getDescription())
        jobs = []
        for job in _jobs:
            if job.getJobType() == job.kJobTypeFolder:
                jobs.append(job)
        return jobs

    def _get_folder(self, session, path, jobs=None):
        if not jobs:
            jobs = self._get_folders(session)

        for job in jobs:
            if path[-1] == job.getName():
                job_path = self._get_folder_path(session, job)
                if path == job_path:
                    return job.getJobId()
        return None
    
    def _create_folders(self, session, path, parent_id=None):
        if not path:
            return parent_id
        name = str(path[0])
                
        newJob = self._MClientAPI.MJob()
        newJob.setName(name)
        newJob.setJobType(self._MClientAPI.MJob.kJobTypeFolder)
        newJob.setPriority(1)
        if parent_id is not None:
            newJob.setParentId(parent_id)
        
        err = self._MClientAPI.ActionCreateFolder(session,newJob)
        if err.getErrorCode() != 0:
            self.log_error('Creating folder %r (in path %r)' % (name, path), err.getDescription())
            self._MClientAPI.Disconnect(session)
            raise Exception(err.getDescription())
        
        logging.getLogger('kabaret.smks_studio.muster').info('-> NEW FOLDER CREATED ' + name + ' ' + str(newJob.getJobId()))
        return self._create_folders(session, path[1:], newJob.getJobId())

    def create_folder(self, session, folder_path, jobs=None):
        if not jobs:
            jobs = self._get_folders(session)
        parent_id = None
        i = 0
        for i, name in enumerate(folder_path):
            _parent_id = self._get_folder(session, folder_path[0:i + 1], jobs)
            if _parent_id is None:
                break
            parent_id = _parent_id
        return self._create_folders(session, folder_path[i:], parent_id)

    def ensure_folder_exists(self, session, filename_object, dept):
        folders = self._get_folders(session)

        project_name = str(self.root().project().name())
        film_seq_shot = filename_object.path_basename().split('-',1)[0]
        job_path = [project_name] + film_seq_shot.split('_') + [dept]
        
        folder_id = self._get_folder(session, job_path, folders)
        if folder_id is None:
            return self.create_folder(session, job_path, folders)
        return folder_id
    
    def get_vray_job_name(self, project_name, scene_path, version, cam_name, render_name):         
        scene_name = os.path.basename(scene_path).split('=')[-1]
        return '%s %s (%s) %s' % (
            project_name, 
            scene_name, 
            version, 
            render_name
        )

    def dict_to_env_str(self, env):
        IS_MUSTER9 = True #getpass.getuser() in ('zwib', 'dee')
        if not IS_MUSTER9:
            # MUSTER8:
            env_str = ','.join(['%s=%s'%(k,v) for k,v in sorted(env.items()) ])
        else:
            # MUSTER9:
            def nice(v):
                r = v
                for c in '\\;=':
                    r = r.replace(c, '\\'+c)
                return r#.replace('/', '\\')
            env_str = ';'.join(['%s=%s'%(k,nice(v)) for k,v in sorted(env.items()) ])
        return env_str

    def submit_vray_job(
            self,  
            dept, project_tools_path,
            scene_object, vrak_object, output_path, version, maya_project_path,
            render_eids, cam_names, vrak_render_layer,
            first, last, step, image_extension, image_width, image_height, env,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True
        ):
        '''
        NB: output_path must be in WORK and not a versionned folder, it will contain versionned folder.
        '''
        from . import maya_render_vrak_hooker

        from smks_studio.flow.organ.organ_procs import utils
        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        session = self.get_session()
        if session is None:
            self.submit_error(scene_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        render_eids = [ str(i) for i in render_eids ]
        cam_names = [ str(i) for i in cam_names ]
        image_extension = str(image_extension)
        
        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Vray Jobs for '+scene_oid)
        
        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        scene_path = str(scene_object.filename.get())
        scene_path = utils.set_version_on_version(scene_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(scene_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/ 
            notes = notes.replace('\n', ' | ')
            
        vrak_path = str(vrak_object.filename.get())
        vrak_path = utils.set_version_on_version(vrak_path, to_set=version, on_version='VALID', messager=messager)

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0]

        logging.getLogger('kabaret.smks_studio.muster').info('-------------- VRay Job --------')
        logging.getLogger('kabaret.smks_studio.muster').info('dept        : %r' % dept)
        logging.getLogger('kabaret.smks_studio.muster').info('scene_path  : %r' % scene_path)
        logging.getLogger('kabaret.smks_studio.muster').info('vrak_path   : %r' % vrak_path)
        logging.getLogger('kabaret.smks_studio.muster').info('output_path : %r' % output_path)
        logging.getLogger('kabaret.smks_studio.muster').info('version     : %r' % version)
        logging.getLogger('kabaret.smks_studio.muster').info('maya_project_path: %r' % maya_project_path)
        logging.getLogger('kabaret.smks_studio.muster').info('cam names   : %r' % cam_names)
        logging.getLogger('kabaret.smks_studio.muster').info('vrak render layer: %r' % vrak_render_layer)
        logging.getLogger('kabaret.smks_studio.muster').info('render eids : %r' % render_eids)
        logging.getLogger('kabaret.smks_studio.muster').info('range       : %r, %r, %r' % (first, last, step))
        logging.getLogger('kabaret.smks_studio.muster').info('extension   : %r' % image_extension)
        logging.getLogger('kabaret.smks_studio.muster').info('width       : %r' % image_width)
        logging.getLogger('kabaret.smks_studio.muster').info('height      : %r' % image_height)
        logging.getLogger('kabaret.smks_studio.muster').info('env         : %r keys' % len(env))
        logging.getLogger('kabaret.smks_studio.muster').info('pools       : %r' % pools)
        logging.getLogger('kabaret.smks_studio.muster').info('priority    : %r' % priority)
        logging.getLogger('kabaret.smks_studio.muster').info('packet_size : %r' % packet_size)
        logging.getLogger('kabaret.smks_studio.muster').info('paused      : %r' % paused)
        logging.getLogger('kabaret.smks_studio.muster').info('--------------------------------')

#        for k in (
#                'HOMEDRIVE', 'HOMEPATH', 
#                'APPDATA', 'LOCALAPPDATA', 
#                'COMPUTERNAME', 'SESSIONNAME', 
#                'TEMP', 'TMP',
#                'USERDOMAIN', 'USERDNSDOMAIN', 'USERDOMAIN_ROAMINGPROFILE', 'USERNAME', 'USERPROFILE',
#            ):
#            try:
#                del env[k]
#            except KeyError:
#                pass
        #env_str = ','.join(['%s=%s' % (k,v) for k,v in sorted(env.items()) ])
        env_str = self.dict_to_env_str(env)

        job_ids = []
        parent_id = self.ensure_folder_exists(session, scene_object, dept)

        for cam_name in cam_names:
            for render_eid in render_eids:
                render_name = render_eid.rsplit('/',1)[-1]
                img_basename = scene_basename+'-Render_'+render_name
                output_folder = os.path.join(output_path, img_basename)
                destination_folder = utils.ensure_folder_version_exists(output_folder, version, messager)
                destination_folder = utils.get_in_repo(destination_folder, messager)
                
                job_name = self.get_vray_job_name(project_name, scene_path, version, cam_name, render_name)
                logging.getLogger('kabaret.smks_studio.muster').info(' -> ' + job_name)
                newJob = self._MClientAPI.MJob()
                newJob.setName(str(job_name))
                
                newJob.setParentId(-1)
                newJob.setDependMode(self._MClientAPI.MJob.kJobDependSuccess)
                newJob.setJobType(self._MClientAPI.MJob.kJobTypeJob)
                
                newJob.setPriority(priority)
                newJob.setPacketType(self._MTemplateAPI.kTemplateMultiframe)
                newJob.setPacketSize(packet_size)
                
                newJob.setTemplateID(37) # this is maya-vray
                #newJob.setMaximumNodes(4)
                newJob.setIncludedPools(pools) # like "pool1,pool2"
                newJob.setProject(project_name)
                newJob.setDepartment(dept)

                ''' Template specific attributes '''
                if notes:
                    newJob.attributeSetString('memo', notes)
                newJob.attributeSetString('job_file', scene_path)
                newJob.attributeSetString('job_project', maya_project_path)
                newJob.attributeSetString('output_folder', destination_folder)
                # Muster parameters for Maya VRay template have changed from start/end_frame to frames_range
                # newJob.attributeSetFloat('start_frame', first)
                # newJob.attributeSetFloat('end_frame', last)
                newJob.attributeSetString('frames_range', '%r-%r' % (first, last))
                newJob.attributeSetFloat('by_frame', step)
                newJob.attributeSetInt('step_by', step)
                newJob.attributeSetInt('MAYADIGITS', 1)
                
                newJob.attributeSetString('environmental_variables', env_str)
                
                image_name = os.path.join(destination_folder, img_basename)

                pre_render_cmd = maya_render_vrak_hooker.get_muster_pre_render_cmd(
                    vrak_path, render_eid, project_name, project_tools_path,
                )
                #pre_render_cmd = '"python \\"import sys; import pprint; pprint.pprint(sys.path)\\"'
                extra = '-rl %s -im %s -of "%s" -x %s -y %s -cam %s -preRender %s' % (
                    vrak_render_layer,
                    image_name,
                    image_extension,
                    image_width,
                    image_height,
                    cam_name,
                    pre_render_cmd,
                )
                #extra = extra.replace('/', '\\')
                newJob.attributeSetString('ADD_FLAGS', str(extra))
                
                # this is not the correct way:
#                if paused:
#                    newJob.setPaused(True)
                # this is:
                newJob.attributeSetInt('overridestatus', paused and 2 or 1)

                if parent_id is not None:
                    newJob.setParentId(parent_id)

                err = self._MClientAPI.ActionSendJob(session, newJob)
                if err.getErrorCode() != 0:
                    self.submit_error(scene_oid, err.getDescription())
                else:
                    job_id = newJob.getJobId()
                    logging.getLogger('kabaret.smks_studio.muster').info('  -> ' + str(job_id))
                    self._log('Job Submitted', 'ID=%r (%s)' % (job_id, scene_oid))
                    job_ids.append(job_id)
                
        self._log('Submited', '%i Vray Job(s) for %s' % (len(job_ids), scene_oid))
        return job_ids

    def submit_nuke_job(
            self,  
            dept, project_tools_path,
            script_object, output_path, version,
            render_node_names,
            first, last, step, image_extension, env,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True, job_path=[]
        ):
        '''
        NB: output_path must be in WORK and a versionned folder, each revision will contain sub folder per write node.
        '''

        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        print "----- Start profiling Muster Submit -----"

        session = self.get_session()
        if session is None:
            self.submit_error(script_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        pools = str(pools)
        image_extension = str(image_extension)
        
        script_oid = str(script_object.oid())
        self._log('Creating', 'Nuke Job for '+script_oid)
        
        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        script_path = str(script_object.filename.get())
        script_path = utils.set_version_on_version(script_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(script_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/ 
            notes = notes.replace('\n', ' | ')

        script_basename = os.path.split(script_path)[-1].split('.', 1)[0]

        render_node_names = [ str(n) for n in render_node_names ]

        logging.getLogger('kabaret.smks_studio.muster').info('-------------- VRay Job --------')
        logging.getLogger('kabaret.smks_studio.muster').info('dept        : %r' % dept)
        logging.getLogger('kabaret.smks_studio.muster').info('script_path : %r' % script_path)
        logging.getLogger('kabaret.smks_studio.muster').info('output_path : %r' % output_path)
        logging.getLogger('kabaret.smks_studio.muster').info('version     : %r' % version)
        logging.getLogger('kabaret.smks_studio.muster').info('render nodes: %r' % render_node_names)
        logging.getLogger('kabaret.smks_studio.muster').info('range       : %r, %r, %r' % (first, last, step))
        logging.getLogger('kabaret.smks_studio.muster').info('extension   : %r' % image_extension)
        logging.getLogger('kabaret.smks_studio.muster').info('env         : %r keys' % str(len(env)))
        logging.getLogger('kabaret.smks_studio.muster').info('pools       : %r' % pools)
        logging.getLogger('kabaret.smks_studio.muster').info('priority    : %r' % priority)
        logging.getLogger('kabaret.smks_studio.muster').info('packet_size : %r' % packet_size)
        logging.getLogger('kabaret.smks_studio.muster').info('paused      : %r' % paused)
        logging.getLogger('kabaret.smks_studio.muster').info('--------------------------------')

        render_folder = utils.ensure_folder_version_exists(output_path, version, messager)
        render_folder = utils.get_in_repo(render_folder, messager)

        job_ids = []
        parent_id = self.ensure_folder_exists(session, script_object, dept)

        for render_node_name in render_node_names:
            img_basename = script_basename+'-Render_'+render_node_name
            output_folder = os.path.join(render_folder, render_node_name)
            if not os.path.exists(output_folder):
                os.mkdir(output_folder)
                
            job_name = '%s %s (%s) %s' % (
                project_name, 
                script_basename, 
                version, 
                render_node_name
            )
            logging.getLogger('kabaret.smks_studio.muster').info(' -> ' + job_name)
            newJob = self._MClientAPI.MJob()
            newJob.setName(str(job_name))
            
            newJob.setParentId(-1)
            newJob.setDependMode(self._MClientAPI.MJob.kJobDependSuccess)
            newJob.setJobType(self._MClientAPI.MJob.kJobTypeJob)
            
            newJob.setPriority(priority)
            newJob.setPacketType(self._MTemplateAPI.kTemplateMultiframe)
            newJob.setPacketSize(packet_size)
            
            newJob.setTemplateID(40) # this is nuke
            #newJob.setMaximumNodes(4)
            newJob.setIncludedPools(pools) # like "pool1,pool2"
            newJob.setProject(project_name)
            newJob.setDepartment(dept)
            
            ''' Template specific attributes '''
            if notes:
                newJob.attributeSetString('memo', notes)
            newJob.attributeSetString('job_file', script_path)
            newJob.attributeSetString('output_folder', output_folder)
            # Muster parameters for Maya VRay template have changed from start/end_frame to frames_range
            # newJob.attributeSetFloat('start_frame', first)
            # newJob.attributeSetFloat('end_frame', last)
            newJob.attributeSetString('frames_range', '%r-%r' % (first, last))
            newJob.attributeSetFloat('by_frame', step)
            newJob.attributeSetInt('step_by', step)
            newJob.attributeSetInt('MAYADIGITS', 1)

            image_name = os.path.join(output_folder, img_basename)+'.%04d.'+image_extension

            this_env = env.copy()            
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE'] = image_name.replace('=', '__MUSTERENV_EQUAL__')
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME'] = image_extension
            env_str = self.dict_to_env_str(this_env)
            newJob.attributeSetString('environmental_variables', env_str)
            
            extra = '-X '+render_node_name
            newJob.attributeSetString('ADD_FLAGS', str(extra))
            
            newJob.attributeSetInt('overridestatus', paused and 2 or 1)

            if parent_id is not None:
                newJob.setParentId(parent_id)

            err = self._MClientAPI.ActionSendJob(session, newJob)
            if err.getErrorCode() != 0:
                self.submit_error(script_oid, err.getDescription())
            else:
                job_id = newJob.getJobId()
                logging.getLogger('kabaret.smks_studio.muster').info('  -> ' + str(job_id))
                self._log('Job Submitted', 'ID=%r (%s)' % (job_id, script_oid))
                job_ids.append(job_id)
                
        self._log('Submited', '%i Nuke Job(s) for %s' % (len(job_ids), script_oid))
        return job_ids

    def submit_nuke_job2(
            self,
            dept, project_tools_path,
            script_object, output_path, version,
            render_node_names,
            first, last, step, image_extension, env,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True, job_path=[]
    ):
        '''
        NB: output_path must be in WORK and a versionned folder, each revision will contain sub folder per write node.
        '''

        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        print "----- Start profiling Muster Submit -----"

        session = self.get_session()
        if session is None:
            self.submit_error(script_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        pools = str(pools)
        image_extension = str(image_extension)

        script_oid = str(script_object.oid())
        self._log('Creating', 'Nuke Job for ' + script_oid)

        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        script_path = str(script_object.filename.get())
        script_path = utils.set_version_on_version(script_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(script_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/
            notes = notes.replace('\n', ' | ')

        script_basename = os.path.split(script_path)[-1].split('.', 1)[0]

        render_node_names = [str(n) for n in render_node_names]

        logging.getLogger('kabaret.smks_studio.muster').info('-------------- VRay Job --------')
        logging.getLogger('kabaret.smks_studio.muster').info('dept        : %r' % dept)
        logging.getLogger('kabaret.smks_studio.muster').info('script_path : %r' % script_path)
        logging.getLogger('kabaret.smks_studio.muster').info('output_path : %r' % output_path)
        logging.getLogger('kabaret.smks_studio.muster').info('version     : %r' % version)
        logging.getLogger('kabaret.smks_studio.muster').info('render nodes: %r' % render_node_names)
        logging.getLogger('kabaret.smks_studio.muster').info('range       : %r, %r, %r' % (first, last, step))
        logging.getLogger('kabaret.smks_studio.muster').info('extension   : %r' % image_extension)
        logging.getLogger('kabaret.smks_studio.muster').info('env         : %r keys' % str(len(env)))
        logging.getLogger('kabaret.smks_studio.muster').info('pools       : %r' % pools)
        logging.getLogger('kabaret.smks_studio.muster').info('priority    : %r' % priority)
        logging.getLogger('kabaret.smks_studio.muster').info('packet_size : %r' % packet_size)
        logging.getLogger('kabaret.smks_studio.muster').info('paused      : %r' % paused)
        logging.getLogger('kabaret.smks_studio.muster').info('--------------------------------')

        job_ids = []
        parent_id = self.ensure_folder_exists(session, script_object, dept)

        for render_node_name in render_node_names:
            render_name = render_node_name
            img_basename = script_basename + '-Render_' + render_name
            output_folder = os.path.join(output_path, img_basename)
            destination_folder = utils.ensure_folder_version_exists(output_folder, version, messager)
            destination_folder = utils.get_in_repo(destination_folder, messager)

            img_basename = script_basename + '-Render_' + render_node_name

            job_name = '%s %s (%s) %s' % (
                project_name,
                script_basename,
                version,
                render_node_name
            )
            logging.getLogger('kabaret.smks_studio.muster').info(' -> ' + job_name)
            newJob = self._MClientAPI.MJob()
            newJob.setName(str(job_name))

            newJob.setParentId(-1)
            newJob.setDependMode(self._MClientAPI.MJob.kJobDependSuccess)
            newJob.setJobType(self._MClientAPI.MJob.kJobTypeJob)

            newJob.setPriority(priority)
            newJob.setPacketType(self._MTemplateAPI.kTemplateMultiframe)
            newJob.setPacketSize(packet_size)

            newJob.setTemplateID(40)  # this is nuke
            # newJob.setMaximumNodes(4)
            newJob.setIncludedPools(pools)  # like "pool1,pool2"
            newJob.setProject(project_name)
            newJob.setDepartment(dept)

            ''' Template specific attributes '''
            if notes:
                newJob.attributeSetString('memo', notes)
            newJob.attributeSetString('job_file', script_path)
            newJob.attributeSetString('output_folder', destination_folder)
            # Muster parameters for Maya VRay template have changed from start/end_frame to frames_range
            # newJob.attributeSetFloat('start_frame', first)
            # newJob.attributeSetFloat('end_frame', last)
            newJob.attributeSetString('frames_range', '%r-%r' % (first, last))
            newJob.attributeSetFloat('by_frame', step)
            newJob.attributeSetInt('step_by', step)
            newJob.attributeSetInt('MAYADIGITS', 1)

            image_name = os.path.join(destination_folder, img_basename) + '.%04d.' + image_extension

            this_env = env.copy()
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE'] = image_name.replace('=', '__MUSTERENV_EQUAL__')
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME'] = image_extension
            env_str = self.dict_to_env_str(this_env)
            newJob.attributeSetString('environmental_variables', env_str)

            extra = '-X ' + render_node_name
            newJob.attributeSetString('ADD_FLAGS', str(extra))

            newJob.attributeSetInt('overridestatus', paused and 2 or 1)

            if parent_id is not None:
                newJob.setParentId(parent_id)

            err = self._MClientAPI.ActionSendJob(session, newJob)
            if err.getErrorCode() != 0:
                self.submit_error(script_oid, err.getDescription())
            else:
                job_id = newJob.getJobId()
                logging.getLogger('kabaret.smks_studio.muster').info('  -> ' + str(job_id))
                self._log('Job Submitted', 'ID=%r (%s)' % (job_id, script_oid))
                job_ids.append(job_id)

        self._log('Submited', '%i Nuke Job(s) for %s' % (len(job_ids), script_oid))
        return job_ids

    def submit_kabaret_mayapy_job(self, dept, project_tools_path, job_object, env=dict(),
                                  pools='SUPA_ALL', priority=1, packet_size=5, paused=True, job_path=[]):
        #FIXME: many things here duplicate from flow.minus.jobs, it should be built from arguments
        print "----- Start profiling Muster Submit -----"

        session = self.get_session()
        if session is None:
            self.submit_error(job_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        pools = str(pools)
        
        job_oid = str(job_object.oid())
        self._log('Creating', 'Kabaret MayaPy Job for '+job_oid)
        
        project_name = str(self.root().project().name())
        
        logging.getLogger('kabaret.smks_studio.muster').info('-------------- Kabaret MayaPy Job --------')
        logging.getLogger('kabaret.smks_studio.muster').info('dept        : %r' % (dept,))
        logging.getLogger('kabaret.smks_studio.muster').info('env         : %r keys' % (len(env),))
        logging.getLogger('kabaret.smks_studio.muster').info('pools       : %r' % (pools,))
        logging.getLogger('kabaret.smks_studio.muster').info('priority    : %r' % (priority,))
        logging.getLogger('kabaret.smks_studio.muster').info('packet_size : %r' % (packet_size,))
        logging.getLogger('kabaret.smks_studio.muster').info('paused      : %r' % (paused,))
        logging.getLogger('kabaret.smks_studio.muster').info('--------------------------------')

        job_ids = []
            
        job_name = '%s %s' % (project_name, job_oid)

        logging.getLogger('kabaret.smks_studio.muster').info(' -> ' + job_name)
        newJob = self._MClientAPI.MJob()
        newJob.setName(str(job_name))
        
        newJob.setParentId(-1)
        newJob.setDependMode(self._MClientAPI.MJob.kJobDependSuccess)
        newJob.setJobType(self._MClientAPI.MJob.kJobTypeJob)
        
        newJob.setPriority(priority)
        # newJob.setPacketType(self._MTemplateAPI.kTemplateMultiframe)
        # newJob.setPacketSize(packet_size)
        
        newJob.setTemplateID(42) # this is shell script
        # newJob.setMaximumNodes(4)
        newJob.setIncludedPools(pools) # like "pool1,pool2"
        newJob.setProject(project_name)
        newJob.setDepartment(dept)

        envset = MayaEnv2015(os.environ.copy())
        env_dict = envset.get_env()

        ''' Template specific attributes '''
        envset.get_mayapy()
        if 1:  # 'SUPA_ALL' in pools:
            # SUPA_ALL pool has only OMAR stations and OMAR does not have maya on the usual path so...
            # also, muster does not support space in exe path so this fucks up:
            # maya_py_path = r'"C:\Program Files\Autodesk\Maya2015\bin\mayapy.exe"'
            # so we're using a bat that launches the exe:
            maya_py_path = os.path.join(
                os.path.dirname(__file__),
                'mayapy_no_space_path.bat'
            )
        newJob.attributeSetString('job_file', maya_py_path)

        env_dict.update(env)
        if 'COMPUTERNAME' in env_dict:
            # Dont override the computer name ! 
            del env_dict['COMPUTERNAME']
        for k, v in env_dict.items():
            if v.lower().startswith('e:'):
                # Dont override stuff about e: (it's system stuff and it's different on OMARS)
                del env_dict[k]
                
        env_dict['SMKS_WORKER_LOG'] = job_object.get_log_filename()
        env_str = self.dict_to_env_str(this_env)
        newJob.attributeSetString('environmental_variables', str(env_str))
        
        worker_module_name = 'smks_studio.mayapy_worker.__init__'
        extra = ' '.join([
            '-m',
            worker_module_name,
            job_oid,
            'exec_job',
        ])
        newJob.attributeSetString('ADD_FLAGS', str(extra))
        
        newJob.attributeSetInt('overridestatus', paused and 2 or 1)

        parent_id = self.ensure_folder_exists(session, job_object, dept)
        if parent_id is not None:
            newJob.setParentId(parent_id)

        err = self._MClientAPI.ActionSendJob(session, newJob)
        if err.getErrorCode() != 0:
            self.submit_error(job_oid, err.getDescription())
        else:
            job_id = newJob.getJobId()
            logging.getLogger('kabaret.smks_studio.muster').info('  -> ' + str(job_id))
            self._log('Job Submitted', 'ID=%r (%s)' % (job_id, job_oid))
            job_ids.append(job_id)
                
        self._log('Submited', '%i Kabaret MayaPy Job(s) for %s' % (len(job_ids), job_oid))

        return job_ids
    
    