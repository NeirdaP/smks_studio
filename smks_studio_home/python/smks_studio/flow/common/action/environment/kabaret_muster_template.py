''' Muster 8 Generic script template class '''

''' Import Muster base modules '''
import MClientAPI
import MTemplateAPI

''' Import Python base lib modules '''
import os.path
import re
import os
import sys


''' Get the template manager singleton '''
manager = MTemplateAPI.MManager.getUniqueClass()


SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON_DIR = r"I:\bin\PythonMuster"
LOCAL_PYTHON_DIR = r"C:\software\PythonMuster"


def install_python_environment(job=None):
    """
    install python environment to run kabaret and add smks_studio to modules path
    :param MClientAPI.MJob job:
    :return: smks_studio path
    """

    if not os.getenv("VIRTUAL_ENV"):  # if virtualenv has not been already installed
        # get python directory and use maya_env virtualenv (without qt)
        system_python_dir = LOCAL_PYTHON_DIR if os.path.isdir(LOCAL_PYTHON_DIR) else DEFAULT_PYTHON_DIR
        virtual_env_path = os.path.join(system_python_dir, "maya_env", "Scripts")
        if not os.path.isdir(virtual_env_path):
            virtual_env_path = os.path.join(DEFAULT_PYTHON_DIR, "maya_env", "Scripts")

        # activate_this is a python script coming from virtualenv which activate the environment
        activate_this = os.path.join(virtual_env_path, "activate_this.py")
        if not os.path.isfile(activate_this):
            print("Cannot find %s !" % activate_this)
            return ""

        exec(open(activate_this).read(), {'__file__': activate_this})

    # install smks_studio path, if the job attribute SMKS_PYTHON_PATH is activated, then use it for
    # the installation --> useful for debugging
    smks_path = SMKS_PYTHON_PATH
    if job and job.attributeIsEnabled("SMKS_PYTHON_PATH"):
        if os.path.isdir(job.attributeGetString("SMKS_PYTHON_PATH")):
            smks_path = job.attributeGetString("SMKS_PYTHON_PATH")
        for path in list(sys.path):
            if 'smks_studio' in path:
                sys.path.remove(path)
        sys.path.append(smks_path)
    return smks_path


def log(message):
    from datetime import datetime
    import platform
    import sys

    now = datetime.now().strftime('Muster_%Y_%m_%d_%Hh%M')
    log_folder = r'L:\__TEMP__\fire\muster'
    log_file = os.path.join(log_folder, now + '.log')
    with open(log_file, 'a') as fp:
        fp.write("%s: OS: %s machine: %s\n" % (sys.executable, platform.platform(), platform.node()))
        if message:
            fp.write(message)
            fp.write('\n')


''' Define a new class derived from MTemplateAPI.MTemplate base class , override required methods '''
class ShellTemplate(MTemplateAPI.MTemplate):
    def __init__(self):
        MTemplateAPI.MTemplate.__init__(self)

        install_python_environment()

        from kabaret.app.session import KabaretSession

        class WorkerSession(KabaretSession):

            def __init__(self, job):
                import json

                super(WorkerSession, self).__init__('KabaretMuster')
                cluster_args = job.attributeGetString("KABARET_CLUSTER_ARGS")
                cluster_args = json.loads(cluster_args)

                self.cmds.Cluster.connect(*cluster_args)
                self.project_oid = ""
                self.env = None

            def get_mayapy(self, job):
                # execute the script
                self.project_oid = job.attributeGetString("KABARET_CONTEXT_OID")
                project = self.get_actor('Flow').get_object(self.project_oid).root().project()
                self.env = project.get_environment('Maya')

                if isinstance(self.env, list):
                    self.env = self.env[0]

                try:
                    executable = os.path.abspath(os.path.join(self.env.install_path.get(), 'bin', 'mayapy.exe'))
                    log(executable)
                    return executable
                except Exception as err:
                    import traceback
                    import time

                    log('----------- CLIENT ACTION ERROR TRACE --------------')
                    traceback.print_exc()
                    log('-------------------------------------------------')
                    log('logging error in client action: %s' % err)
                return None

            @staticmethod
            def muster_log(message, job=None):
                from datetime import datetime
                import platform
                import sys
                import os

                if job is not None:
                    job_name = job.getName()
                else:
                    job_name = "Server"
                now = datetime.now().strftime('Muster_%Y_%m_%d_%Hh%M')
                log_folder = r'L:\__TEMP__\fire\dispatcher\%s\%s' % (job_name, platform.node())
                try:
                    os.makedirs(log_folder)
                except OSError:
                    pass
                log_file = os.path.join(log_folder, now + '.log')
                with open(log_file, 'a') as fp:
                    fp.write("%s: OS: %s" % (sys.executable, platform.platform()))
                    if message:
                        fp.write(str(message))
                        fp.write('\n')




        self.WorkerSession = WorkerSession
        self.session = None

        self.setID(4101)
        self.setName("SMKS KABARET test")
        self.setIconFilename("shell.png")
        self.setDescription("Single node shell script")
        self.setTemplateLogic(MTemplateAPI.kTemplateSingleCommand)
        self.setDefaultPriority(1)
        self.setDefaultPools("")
        self.setDefaultExcludedPools("")
        self.setMaximumLicenses(0)
        self.setEnableAdditionalFlagsField(True)

        ''' Submission form items allocation '''
        scriptFile = MTemplateAPI.MTemplateItemFile("SCRIPTFILE","Script file","Specifies the shell script file to execute","",1,1,1,"*.*")
        scriptFlags = MTemplateAPI.MTemplateItemString("SCRIPTFLAGS","Flags","Specifies the flags for the script","",1,0,0);
        self.addSubmissionItem(scriptFile)
        self.addSubmissionItem(scriptFlags)

        smks_path = MTemplateAPI.MTemplateItemString("SMKS_PYTHON_PATH","smks_studio path","Specify smks_studio module path", SMKS_PYTHON_PATH,1,0,0)
        env_oid_item = MTemplateAPI.MTemplateItemString("ENV_OID", "Environment oid", "Specify the Environment oid", "0", 1, 0, 0)
        cluster_args_item = MTemplateAPI.MTemplateItemString("KABARET_CLUSTER_ARGS", "Cluster arguments",
                                                             "Specify the arguments to send to cluster", "0", 1, 0, 0)

        self.addSubmissionItem(env_oid_item)
        self.addSubmissionItem(cluster_args_item)
        self.addSubmissionItem(smks_path)

        ''' items mapping to Muster default tags '''
        self.addMapping("SCRIPTFILE","job_file")

        ''' Windows support '''
        self.platformWindows.setPlatformEnabled(True)
        self.platformWindows.setEnableErrorCheck(True)
        self.platformWindows.setEnabledByDefault(True)
        self.platformWindows.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("SHELLCMD","Script interpreter executable","Specifies the windows CMD executable","c:\\windows\\system32\\cmd.exe",0,0,1,"*.exe")
        self.platformWindows.addClientConfigurationItem(applicationPath)

        ''' OSX support '''
        self.platformOSX.setPlatformEnabled(True)
        self.platformOSX.setEnableErrorCheck(True)
        self.platformOSX.setEnabledByDefault(True)
        self.platformOSX.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("SHELLCMD","Script interpreter executable","Specifies the OS X script executable","/bin/sh",0,0,1,"*.exe")
        self.platformOSX.addClientConfigurationItem(applicationPath)

        ''' Linux support '''
        self.platformLinux.setPlatformEnabled(True)
        self.platformLinux.setEnableErrorCheck(True)
        self.platformLinux.setEnabledByDefault(True)
        self.platformLinux.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("SHELLCMD","Script interpreter executable","Specifies the Linux script executable","/bin/sh",0,0,1,"*.exe")
        self.platformLinux.addClientConfigurationItem(applicationPath)

    ''' virtual functions overrides '''
    def onBuildCommandLine(self, platform, job, chunk, clientTemplatePreferences,instanceNum):
        renderCmd = ""
        if platform == MClientAPI.kPlatformWindows:
            renderCmd += "/C "

        if job.attributeIsEnabled(manager.resolveMappingToJob(self.getID(),"SCRIPTFILE")):
            renderCmd += job.attributeGetString(manager.resolveMappingToJob(self.getID(),"SCRIPTFILE")) + " "

        if job.attributeIsEnabled(manager.resolveMappingToJob(self.getID(),"SCRIPTFLAGS")):
            if platform != MClientAPI.kPlatformWindows:
                renderCmd += "-c "
            renderCmd += job.attributeGetString(manager.resolveMappingToJob(self.getID(),"SCRIPTFLAGS"))

        addFlags = job.attributeGetString("ADD_FLAGS")
        if len(addFlags) > 0:
            renderCmd += " " + addFlags
        environment = MClientAPI.MEnvironment(True)
        environment = self.onBuildEnvironment(job, chunk, clientTemplatePreferences, environment)
        return renderCmd

    def onBuildEnvironment(self, job, chunk, clientTemplatePreferences, existingEnvironment):
        if not self.session:
            self.session = self.WorkerSession(job)
        environment = existingEnvironment
        smks_path = install_python_environment(job=job)
        self.session.muster_log(smks_path, job)

        import smks_studio.flow.common.dcc_scripts.maya.process.startup as maya_startup

        PYTHONPATH = []
        if existingEnvironment.hasValue('PYTHONPATH'):
            PYTHONPATH = existingEnvironment.getValue('PYTHONPATH').split(';')
        userSetup_path = os.path.dirname(maya_startup.__file__)

        PYTHONPATH.append(smks_path)
        PYTHONPATH.append(os.path.abspath(userSetup_path))
        PATH = [path for path in os.environ.get("PATH", '').split(';') if 'python' not in path.lower()]
        os.environ["PATH"] = ';'.join(PATH)

        environment.setValue('PATH', os.environ["PATH"])
        environment.setValue('PYTHONPATH', ';'.join(PYTHONPATH))
        environment.setValue('SMKS_STUDIO_HOME', smks_path.replace('\\', '/'))
        environment.setValue('KABARET_ENVIRONMENT_OID', job.attributeGetString("ENV_OID"))
        self.session.muster_log("JOB ENV: %s"  % PYTHONPATH, job)

        return environment

    def onGetApplicationPath(self,job,chunk,clientTemplatePreferences,pathOut ):
        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(clientTemplatePreferences['SHELLCMD'])
        return MTemplateAPI.MTemplateError()

    def onGetApplicationStartingFolder(self,job,chunk,clientTemplatePreferences,pathOut):
        scriptPath = os.path.dirname(os.path.abspath(clientTemplatePreferences['SHELLCMD']))
        if job.attributeIsEnabled(manager.resolveMappingToJob(self.getID(),"SCRIPTFILE")):
            scriptPath = job.attributeGetString(manager.resolveMappingToJob(self.getID(),"SCRIPTFILE"))
            scriptPath = os.path.dirname(os.path.abspath(scriptPath))
        pathOut.setString(scriptPath)
        return MTemplateAPI.MTemplateError()

    def onCheckLog(self,job,chunk,clientTemplatePreferences,log,warnings,errors,silencedWarnings,silencedErrors):
        import re
        regex_fatalmaya = re.compile('Fatal Error. Attempting to save in')
        badShutdown = 0 if not regex_fatalmaya.search(log) else 1
        if badShutdown:
            return MTemplateAPI.MTemplateError(3, "Fatal Error",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeError)

        # lines = log.split("\n")

        # for idx, val in enumerate(lines):
        #     marker = manager.checkForLineParsingOverrides(job,chunk,val,idx)
        #     if marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerError:
        #         errors.append(marker)
        #     elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerWarning:
        #         warnings.append(marker)
        #     elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerSilenceError:
        #         ''' The builtin parser has a skip rule for this line, do not include it in the warnings/errors but in the silenced errors'''
        #         silencedErrors.append(marker)
        #     elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerSilenceWarning:
        #         ''' The builtin parser has a skip rule for this line, do not include it in the warnings/errors but in the silenced warnings'''
        #         silencedWarnings.append(marker)
        #     else:
        #         ''' We have no fixed rule , parse the line according to the template logic '''
        #         baseError = -1
        #         baseWarning = -1
        #         length = -1
        #         baseError = val.lower().find("error")
        #         baseWarning = val.lower().find("warning")

        #         if baseError != -1:
        #             length = len(val)-baseError;
        #             marker = MClientAPI.MTextFileMarker(MClientAPI.MTextFileMarker.kFileMarkerError,idx,baseError,length)
        #             errors.append(marker)
        #         if baseWarning != -1:
        #             length = len(val)-baseWarning;
        #             marker = MClientAPI.MTextFileMarker(MClientAPI.MTextFileMarker.kFileMarkerWarning,idx,baseWarning,length)
        #             warnings.append(marker)

        # if len(errors) > 0 and len(warnings) > 0:
        #     return MTemplateAPI.MTemplateError(2,"Errors and warnings reported in the log. Please check the chunk details for a detailed list",MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        # elif len(errors) > 0:
        #     return MTemplateAPI.MTemplateError(2,"Errors reported in the log. Please check the chunk details for a detailed list",MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        # elif len(warnings) > 0:
        #     return MTemplateAPI.MTemplateError(1,"Warning reported in the log. Please check the chunk details for a detailed list",MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)

        return MTemplateAPI.MTemplateError()

    def onCheckExitCode(self,job,chunk,clientTemplatePreferences,exitCode):
        if exitCode != 0:
            return MTemplateAPI.MTemplateError(exitCode, "%d Exit code different from expected 0 value" % exitCode,MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        return MTemplateAPI.MTemplateError()

''' Create an instance of the template class and install it into the template manager context '''
template = ShellTemplate()
manager.installPyTemplate(template)
