''' Muster 8 Maya Vray base template class '''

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


''' Define a new class derived from MTemplateAPI.MTemplate base class , override required methods '''
class NukeSmksTemplate(MTemplateAPI.MTemplate):

    def __init__(self):
        MTemplateAPI.MTemplate.__init__(self)

        install_python_environment()

        from kabaret.app.session import KabaretSession
        from kabaret.app.actors.flow import Flow
        from kabaret.app.actors.flow.actor import ProjectRegistryValueStore

        class WorkerFlow(Flow):
            def __init__(self, session, **kwargs):
                super(WorkerFlow, self).__init__(session, **kwargs)
                self.actor_name = Flow.__name__
                self._session._register_actor(self)
                self.users_root = None

            def on_session_connected(self):
                cluster = self.session().get_actor('Cluster')
                db = cluster.get_db()
                cluster_name = cluster.get_cluster_name()
                self._project_list_value_store = ProjectRegistryValueStore(
                    db, cluster_name
                )
                self.touch_unsubscribe = None

        class WorkerSession(KabaretSession):

            def __init__(self, job):
                import json

                super(WorkerSession, self).__init__('KabaretNukeMuster')
                cluster_args = job.attributeGetString("KABARET_CLUSTER_ARGS")
                cluster_args = json.loads(cluster_args)

                self.cmds.Cluster.connect(*cluster_args)
                self.env_oid = job.attributeGetString("ENV_OID")
                self.env = self.get_actor('Flow').get_object(self.env_oid)

            def _create_actors(self):
                WorkerFlow(self)

            def _on_cluster_connected(self):
                self.get_actor('Flow').on_session_connected()

            @staticmethod
            def get_log_file(job_name):
                from datetime import datetime
                import tempfile

                now = datetime.now().strftime('Muster_%Y_%m_%d_%Hh%M')
                log_folder = 'smks_muster_log/%s' % job_name
                log_folder = os.path.join(tempfile.gettempdir(), log_folder)
                try:
                    os.makedirs(log_folder)
                except OSError:
                    pass
                return os.path.join(log_folder, now + '.log')

            @staticmethod
            def muster_log(message, job=None):
                import platform
                import sys

                if job is not None:
                    job_name = job.getName()
                else:
                    job_name = "Server"
                log_file = WorkerSession.get_log_file(job_name)

                with open(log_file, 'a') as fp:
                    fp.write("%s: OS: %s" % (sys.executable, platform.platform()))
                    if message:
                        fp.write(message)
                        fp.write('\n')

            def get_executable(self, job):
                # execute the script
                self.env_oid = job.attributeGetString("ENV_OID")
                self.env = self.get_actor('Flow').get_object(self.env_oid)
                try:
                    executable = self.env.find_exe()
                    self.muster_log(executable)
                    return executable
                except Exception as err:
                    import traceback
                    import time

                    self.muster_log('----------- CLIENT ACTION ERROR TRACE --------------')
                    traceback.print_exc()
                    self.muster_log('-------------------------------------------------')
                    self.muster_log('logging error in client action: %s' % err)
                return None

        self.WorkerSession = WorkerSession
        self.session = None

        MTemplateAPI.MTemplate.__init__(self)
        self.setID(4096)
        self.setName("SMKS Nuke")
        self.setIconFilename("nuke.png")
        self.setDescription("Nuke render")
        self.setTemplateLogic(MTemplateAPI.kTemplateMultiframe)
        self.setDefaultPriority(1)
        self.setDefaultPools("")
        self.setDefaultExcludedPools("")
        self.setMaximumLicenses(0)
        self.setLicensesGroup("Nuke-licensing")
        self.setDelayGroup("Nuke")
        self.setDelay(0)
        self.setEnableAdditionalFlagsField(True)

        ''' Multiframe template specific settings '''
        self.multiframe.setEnableFrameCheck(True)
        self.multiframe.setEnableMovieAssembler(True)
        self.multiframe.setCanProvideFramesMask(False)
        self.multiframe.setSupportsRenderLayerFlag(False)

        ''' Submission form items allocation '''
        nukeFile = MTemplateAPI.MTemplateItemFile("NUKEFILENAME", "Scene file",
                                                  "Specifies the Nuke scene file to render", "", 0, 1, 1, "*.nk")
        nukeFrames = MTemplateAPI.MTemplateItemFramesRange("NUKEFRAMES", "Frames",
                                                           "Specifies the frames ranges for the rendering job in the 1-10x1s1n1,... form",
                                                           "1-10", 0, 0, 1)

        self.addSubmissionItem(nukeFile)
        self.addSubmissionItem(nukeFrames)

        ''' items mapping to Muster default tags '''
        self.addMapping("NUKEFRAMES", "frames_range")
        self.addMapping("NUKEFILENAME", "job_file")

        ''' Additional flags '''
        customFlags = MTemplateAPI.MTemplateItemString("CUSTOM_FLAGS",
                                                       "Custom flags",
                                                       "Specify additional flags to concatenate to the command line",
                                                       "",
                                                       1, 0, 0)

        env_oid_item = MTemplateAPI.MTemplateItemString("ENV_OID",
                                                        "Environment oid",
                                                        "Specify the Environment oid",
                                                        "0",
                                                        1, 0, 0)

        cluster_args_item = MTemplateAPI.MTemplateItemString("KABARET_CLUSTER_ARGS",
                                                             "Cluster arguments",
                                                             "Specify the arguments to send to cluster",
                                                             "0",
                                                             1, 0, 0)

        smks_path = MTemplateAPI.MTemplateItemString("SMKS_PYTHON_PATH",
                                                     "smks_studio path",
                                                     "Specify smks_studio module path",
                                                     SMKS_PYTHON_PATH,
                                                     1, 0, 0)

        output_basename = MTemplateAPI.MTemplateItemString("NUKE_OUTPUT_BASENAME",
                                                           "output_basename",
                                                           "output_basename",
                                                           "",
                                                           1, 0, 0)

        smks_folder_oid = MTemplateAPI.MTemplateItemString("SMKS_FOLDER_OID",
                                                           "smks_folder_oid",
                                                           "smks_folder_oid",
                                                           "",
                                                           1, 0, 0)

        start_callback_oid = MTemplateAPI.MTemplateItemString("START_CALLBACK_OID",
                                                              "Start callback oid",
                                                              "Start callback oid",
                                                              "",
                                                              1, 0, 0)

        end_callback_oid = MTemplateAPI.MTemplateItemString("END_CALLBACK_OID",
                                                            "End callback oid",
                                                            "End callback oid",
                                                            "",
                                                            1, 0, 0)

        self.addSubmissionAdditionalItem("Custom flags",customFlags)
        self.addSubmissionItem(env_oid_item)
        self.addSubmissionItem(cluster_args_item)
        self.addSubmissionItem(smks_path)
        self.addSubmissionItem(output_basename)
        self.addSubmissionItem(smks_folder_oid)
        self.addSubmissionItem(start_callback_oid)
        self.addSubmissionItem(end_callback_oid)

        ''' Windows support '''
        self.platformWindows.setPlatformEnabled(True)
        self.platformWindows.setEnableErrorCheck(True)
        self.platformWindows.setEnabledByDefault(True)
        self.platformWindows.setFramesFloating(0)
        self.platformWindows.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("NUKEHOME", "Nuke root folder",
                                                              "Path to Nuke executable root folder",
                                                              r"I:\bin\TheFoundry\Nuke10.0v1", 0, 0, 1)
        executablePath = MTemplateAPI.MTemplateItemFile("NUKEAPP", "Nuke batch executable", "Path to Nuke executable",
                                                        r"I:\bin\TheFoundry\Nuke10.0v1\Nuke10.0.exe", 0, 0, 1, "*.exe")

        self.platformWindows.addClientConfigurationItem(startingFolderPath)
        self.platformWindows.addClientConfigurationItem(executablePath)

        ''' OSX support '''
        self.platformOSX.setPlatformEnabled(True)
        self.platformOSX.setEnableErrorCheck(True)
        self.platformOSX.setEnabledByDefault(True)
        self.platformOSX.setFramesFloating(0)
        self.platformOSX.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("NUKEHOME", "Nuke root folder",
                                                              "Path to Nuke executable root folder",
                                                              "/usr/local/Nuke6.0v5/Nuke6.0v5.app", 0, 0, 1)
        executablePath = MTemplateAPI.MTemplateItemFile("NUKEAPP", "Nuke batch executable", "Path to Nuke executable",
                                                        "/usr/local/Nuke6.0v5/Nuke6.0v5.app/Nuke6.0v5", 0, 0, 1, "*")
        self.platformOSX.addClientConfigurationItem(startingFolderPath)
        self.platformOSX.addClientConfigurationItem(executablePath)

        ''' Linux support '''
        self.platformLinux.setPlatformEnabled(True)
        self.platformLinux.setEnableErrorCheck(True)
        self.platformLinux.setEnabledByDefault(True)
        self.platformLinux.setFramesFloating(0)
        self.platformLinux.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("NUKEHOME", "Nuke root folder",
                                                              "Path to Nuke executable root folder",
                                                              "/usr/local/Nuke6.0v5", 0, 0, 1)
        executablePath = MTemplateAPI.MTemplateItemFile("NUKEAPP", "Nuke batch executable", "Path to Nuke executable",
                                                        "/usr/local/Nuke6.0v5/Nuke6.0v5", 0, 0, 1, "*")
        self.platformLinux.addClientConfigurationItem(startingFolderPath)
        self.platformLinux.addClientConfigurationItem(executablePath)

    def onBuildCommandLine(self, platform, job, chunk, clientTemplatePreferences, instanceNum):
        renderCmd = "-V " + job.attributeGetString("ADD_FLAGS")
        renderCmd += " -F " + '%.0f' % chunk.getStartFrame()
        renderCmd += "-" + '%.0f' % chunk.getEndFrame()
        renderCmd += "x" + '%.0f' % chunk.getByFrame()
        renderCmd += " -x \"" + job.attributeGetString(manager.resolveMappingToJob(self.getID(), "NUKEFILENAME")) + "\""
        return renderCmd

    def onBuildAdditionalParameters(self, attributes):
        renderCmd = ""
        if (attributes.isEnabled("CUSTOM_FLAGS")):
            renderCmd += attributes.getString("CUSTOM_FLAGS")
        return renderCmd

    def onGetApplicationPath(self, job, chunk, clientTemplatePreferences, pathOut):
        pathOut.setString(clientTemplatePreferences['NUKEAPP'])
        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(self.session.get_executable(job))
        if self.session:
                del self.session
        self.session = None
        return MTemplateAPI.MTemplateError()

    def onGetApplicationStartingFolder(self, job, chunk, clientTemplatePreferences, pathOut):
        pathOut.setString(clientTemplatePreferences['NUKEHOME'])
        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(os.path.dirname(self.session.get_executable(job)))
        if self.session:
                del self.session
        self.session = None
        return MTemplateAPI.MTemplateError()

    def onCheckForSubframeAdvancingString(self, job, chunk, line):
        return 0

    def onCheckForSubframeProgress(self, job, chunk, line, progressOut):
        return 0

    def onCheckForFramesMask(self, job, chunk, line, prefixOut):
        return 0

    def onCheckForFramesMaskForLayer(self, job, chunk, line, prefixOut, layerOut):
        return 0

    def onGetFlagForRenderLayers(self, job, layers):
        return ""

    def onCheckLogLine(self, job, chunk, clientTemplatePreferences, line, lineNum, warnings, errors,
                       silencedWarnings, silencedErrors):
        return MTemplateAPI.MTemplateError()

    def onCheckLog(self, job, chunk, clientTemplatePreferences, log, warnings, errors, silencedWarnings,
                   silencedErrors):
        lines = log.split("\n")

        for idx, val in enumerate(lines):
            marker = manager.checkForLineParsingOverrides(job, chunk, val, idx)
            if marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerError:
                errors.append(marker)
            elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerWarning:
                warnings.append(marker)
            elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerSilenceError:
                ''' The builtin parser has a skip rule for this line, do not include it in the warnings/errors but in the silenced errors'''
                silencedErrors.append(marker)
            elif marker.getType() == MClientAPI.MTextFileMarker.kFileMarkerSilenceWarning:
                ''' The builtin parser has a skip rule for this line, do not include it in the warnings/errors but in the silenced warnings'''
                silencedWarnings.append(marker)
            else:
                ''' We have no fixed rule , parse the line according to the template logic '''
                baseError = -1
                baseWarning = -1
                length = -1
                baseError = val.lower().find("error")
                baseWarning = val.lower().find("warning")

                if baseError != -1:
                    length = len(val) - baseError;
                    marker = MClientAPI.MTextFileMarker(MClientAPI.MTextFileMarker.kFileMarkerError, idx, baseError,
                                                        length)
                    errors.append(marker)
                if baseWarning != -1:
                    length = len(val) - baseWarning;
                    marker = MClientAPI.MTextFileMarker(MClientAPI.MTextFileMarker.kFileMarkerWarning, idx, baseWarning,
                                                        length)
                    warnings.append(marker)

        if len(errors) > 0 and len(warnings) > 0:
            return MTemplateAPI.MTemplateError(2,
                                               "Errors and warnings reported in the log. Please check the chunk details for a detailed list",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        elif len(errors) > 0:
            return MTemplateAPI.MTemplateError(2,
                                               "Errors reported in the log. Please check the chunk details for a detailed list",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        elif len(warnings) > 0:
            return MTemplateAPI.MTemplateError(1,
                                               "Warning reported in the log. Please check the chunk details for a detailed list",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)

        return MTemplateAPI.MTemplateError()

    def onCheckExitCode(self, job, chunk, clientTemplatePreferences, exitCode):
        if self.session:
            del self.session
            self.session = None
        if exitCode != 0:
            return MTemplateAPI.MTemplateError(exitCode, "Exit code %d different from expected 0 value" % exitCode,
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)

        return MTemplateAPI.MTemplateError()

    def onBuildEnvironment(self, job, chunk, clientTemplatePreferences, existingEnvironment):
        if not self.session:
            self.session = self.WorkerSession(job)
        environment = existingEnvironment
        smks_path = install_python_environment(job)

        env_dict = self.session.env.get_env(None, for_rendering=True)
        self.session.muster_log("SMKS PATH " + smks_path, job)
        self.session.muster_log("COMPUTERNAME " + os.getenv("COMPUTERNAME"), job)
        self.session.muster_log(repr(self.session.env), job)
        self.session.muster_log(repr(self.session.env.oid()), job)

        for key, value in env_dict.items():
            self.session.muster_log("%s=%s" % (key, value), job)
            environment.setValue(key, value)

        import smks_studio
        import smks_studio.flow.common.dcc_scripts.nuke
        NUKE_PATH = []
        if existingEnvironment.hasValue('NUKE_PATH'):
               NUKE_PATH = existingEnvironment.getValue('NUKE_PATH').split(';')
        nuke_start = os.path.dirname(smks_studio.flow.common.dcc_scripts.nuke.__file__)
        smks_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        NUKE_PATH.append(os.path.abspath(nuke_start))
        environment.setValue('NUKE_PATH', ';'.join(NUKE_PATH))

        self.session.muster_log(smks_path)
        self.session.muster_log(nuke_start)

        PYTHONPATH = []
        if existingEnvironment.hasValue('PYTHONPATH'):
            PYTHONPATH = existingEnvironment.getValue('PYTHONPATH').split(';')
        if not smks_path:
            raise RuntimeError("Cannot find SMKS Path")
        if not os.path.exists(smks_path):
            raise RuntimeError("Cannot find SMKS Path %r" % smks_path)
        PYTHONPATH.append(smks_path)
        environment.setValue('PYTHONPATH', ';'.join(PYTHONPATH))
        environment.setValue('SMKS_STUDIO_HOME', smks_path.replace('\\', '/'))
        environment.setValue('KABARET_ENVIRONMENT_OID', self.session.env_oid)
        return environment

    def onApplicationFinder(self, moduleRegExp, moduleTag):
        ''' Search nuke '''
        moduleTag.setString("Nuke")
        platform = MClientAPI.GetPlatform()
        moduleRegExp.setString("Nuke\d+\.\dv\d+.*?")
        return MTemplateAPI.kTemplateScanModule

    def onFindApplication(self, basePath, clientTemplatePreferences):
        pass

    def onModuleFound(self, moduleExec, modulePath, clientTemplatePreferences):
        platform = MClientAPI.GetPlatform()
        basePath = modulePath.getString()
        baseModule = moduleExec.getString()
        clientTemplatePreferences["NUKEHOME"] = basePath
        clientTemplatePreferences["NUKEAPP"] = os.path.join(basePath, baseModule)
        return 1


''' Create an instance of the template class and install it into the template manager context '''
template = NukeSmksTemplate()
manager.installPyTemplate(template)
