''' Muster 8 Blender template class '''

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
class SmksBlenderTemplate(MTemplateAPI.MTemplate):
    def __init__(self):
        MTemplateAPI.MTemplate.__init__(self)

        smks_path = install_python_environment()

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

                super(WorkerSession, self).__init__('KabaretMuster')
                cluster_args = job.attributeGetString("KABARET_CLUSTER_ARGS")
                cluster_args = json.loads(cluster_args)

                self.cmds.Cluster.connect(*cluster_args)
                self.env_oid = ""
                self.env = None

            def _create_actors(self):
                WorkerFlow(self)

            def _on_cluster_connected(self):
                self.get_actor('Flow').on_session_connected()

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
                log_folder = r'C:\system\MUSTER\%s\%s' % (job_name.strip().replace(':', ''), platform.node())
                try:
                    os.makedirs(log_folder)
                except OSError as e:
                    print(e)
                log_file = os.path.join(log_folder, now + '.log')
                with open(log_file, 'a') as fp:
                    fp.write("%s: OS: %s" % (sys.executable, platform.platform()))
                    if message:
                        fp.write('\n')
                        fp.write(message)
                        fp.write('\n')

            def get_executable(self, job):
                smks_path = install_python_environment(job=job)
                self.muster_log(smks_path.replace(" ", "_"))
                # execute the script
                self.env_oid = job.attributeGetString("ENV_OID")
                self.env = self.get_actor('Flow').get_object(self.env_oid)

                try:
                    executable = self.env.get_editor()
                    return executable
                except Exception as err:
                    import traceback
                    import time

                    self.muster_log('----------- CLIENT ACTION ERROR TRACE --------------', job)
                    traceback.print_exc()
                    self.muster_log('-------------------------------------------------', job)
                    self.muster_log('logging error in client action: %s' % err, job)
                return None

        self.WorkerSession = WorkerSession
        self.session = None
        self.setID(44449)
        self.setName("SMKS Blender TEST")
        self.setIconFilename("blender.png")
        self.setDescription("Blender render")
        self.setTemplateLogic(MTemplateAPI.kTemplateMultiframe)
        self.setDefaultPriority(1)
        self.setDefaultPools("")
        self.setDefaultExcludedPools("")
        self.setMaximumLicenses(0)
        self.setLicensesGroup("Blender-licensing")
        self.setDelayGroup("Blender")
        self.setDelay(0)
        self.setEnableAdditionalFlagsField(True)

        ''' Multiframe template specific settings '''
        self.multiframe.setEnableFrameCheck(True)
        self.multiframe.setEnableMovieAssembler(True)
        self.multiframe.setCanProvideFramesMask(True)
        self.multiframe.setSupportsRenderLayerFlag(False)

        ''' Submission form items allocation '''
        blenderFile = MTemplateAPI.MTemplateItemFile("BLENDERFILE", "Scene file",
                                                     "Specifies the Blender scene file to render", "", 0, 1, 1,
                                                     "*.blend")
        blenderOutput = MTemplateAPI.MTemplateItemFolder("BLENDEROUTPUT", "Output folder",
                                                         "Specifies the Blender output folder to render", "", 0, 1, 1)
        blenderFrames = MTemplateAPI.MTemplateItemFramesRange("BLENDERFRAMES", "Frames",
                                                              "Specifies the frames ranges for the rendering job in the 1-10x1s1n1,... form",
                                                              "1-10", 0, 0, 1)
        blenderOutputFile = MTemplateAPI.MTemplateItemString("BLENDEROUTPUTFILE", "Output file basename",
                                                         "Specifies the Blender output file to render", "rendered.####.png",
                                                             0, 1, 1)
        self.addSubmissionItem(blenderFile)
        self.addSubmissionItem(blenderFrames)
        self.addSubmissionItem(blenderOutput)
        self.addSubmissionItem(blenderOutputFile)

        ''' items mapping to Muster default tags '''
        self.addMapping("BLENDERFRAMES", "frames_range")
        self.addMapping("BLENDERFILE", "job_file")
        self.addMapping("BLENDEROUTPUT", "output_folder")

        ''' Additional flags '''
        customFlags = MTemplateAPI.MTemplateItemString("CUSTOM_FLAGS",
                                                       "Custom flags",
                                                       "Specify additional flags to concatenate to the command line",
                                                       "",
                                                       1, 0, 0)

        smks_path = MTemplateAPI.MTemplateItemString("SMKS_PYTHON_PATH",
                                                     "smks_studio path",
                                                     "Specify smks_studio module path",
                                                     SMKS_PYTHON_PATH,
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

        self.addSubmissionAdditionalItem("Custom flags", customFlags)
        self.addSubmissionItem(env_oid_item)
        self.addSubmissionItem(cluster_args_item)
        self.addSubmissionItem(smks_path)
        self.addSubmissionItem(start_callback_oid)
        self.addSubmissionItem(end_callback_oid)

        ''' Windows support '''
        self.platformWindows.setPlatformEnabled(True)
        self.platformWindows.setEnableErrorCheck(True)
        self.platformWindows.setEnabledByDefault(True)
        self.platformWindows.setFramesFloating(0)
        self.platformWindows.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("BLENDERHOME", "Blender root folder",
                                                              "Path to Blender executable root folder",
                                                              r"I:\bin\blender\VALID", 0, 0, 1)
        self.platformWindows.addClientConfigurationItem(startingFolderPath)

        ''' OSX support '''
        self.platformOSX.setPlatformEnabled(True)
        self.platformOSX.setEnableErrorCheck(True)
        self.platformOSX.setEnabledByDefault(True)
        self.platformOSX.setFramesFloating(0)
        self.platformOSX.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("BLENDERHOME", "Blender root folder",
                                                              "Path to Blender executable root folder",
                                                              "/Applications/Blender/Blender.app", 0, 0, 1)
        self.platformOSX.addClientConfigurationItem(startingFolderPath)

        ''' Linux support '''
        self.platformLinux.setPlatformEnabled(True)
        self.platformLinux.setEnableErrorCheck(True)
        self.platformLinux.setEnabledByDefault(True)
        self.platformLinux.setFramesFloating(0)
        self.platformLinux.setDetectionLogic(MTemplateAPI.kProcessDirect)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("BLENDERHOME", "Blender root folder",
                                                              "Path to Blender executable root folder",
                                                              "/usr/local/Blender", 0, 0, 1)
        self.platformLinux.addClientConfigurationItem(startingFolderPath)

    @staticmethod
    def make_bat(job, environment, cmd):
        from datetime import datetime
        import platform
        import sys
        import os

        now = datetime.now().strftime('Muster_%Y_%m_%d_%Hh%M')
        log_folder = r'L:\__TEMP__\fire\muster\%s\%s' % (job.getName(), platform.node())
        try:
            os.makedirs(log_folder)
        except OSError:
            pass
        log_file = os.path.join(log_folder, now + '.bat')
        with open(log_file, 'w') as fp:
            fp.write("%% %s: OS: %s" % (sys.executable, platform.platform()))
            for key, value in environment.map.items():
                fp.write("SET %s=%r" % (key, value))
                fp.write('\n')
            fp.write(cmd)
            fp.write('\n')

    def onGetApplicationPath(self, job, chunk, clientTemplatePreferences, pathOut):
        import subprocess

        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(self.session.get_executable(job))

        # Set Blender Settings to CUDA to optimize perf
        if "blender" in self.session.get_executable(job):
            blender_exe = self.session.get_executable(job)
            script_path = r"L:\__TEMP__\jdubacq\automation\set-device-pref.py"
            subprocess.call([blender_exe, "-b", "--python", script_path], shell=True)

        return MTemplateAPI.MTemplateError()

    def onBuildEnvironment(self, job, chunk, clientTemplatePreferences, existingEnvironment):
        import sys
        if not self.session:
            self.session = self.WorkerSession(job)
        environment = existingEnvironment
        smks_path = install_python_environment(job=job)
        self.session.muster_log(smks_path, job)

        from smks_studio.flow.common.dcc_scripts.blender import blender_scripts

        PYTHONPATH = []
        if existingEnvironment.hasValue('PYTHONPATH'):
            PYTHONPATH = existingEnvironment.getValue('PYTHONPATH').split(';')
        PYTHONPATH.append(smks_path)
        environment.setValue('PYTHONPATH', ';'.join(PYTHONPATH))
        environment.setValue('SMKS_STUDIO_HOME', smks_path.replace('\\', '/'))
        environment.setValue('KABARET_ENVIRONMENT_OID', job.attributeGetString("ENV_OID"))

        environment.setValue("BLENDER_USER_SCRIPTS", os.path.dirname(blender_scripts.__file__))
        self.session.muster_log(os.path.dirname(blender_scripts.__file__), job)
        print("Sleeping for cooldown")
        time.sleep(5)
        return environment

    ''' virtual functions overrides '''
    def onBuildCommandLine(self, platform, job, chunk, clientTemplatePreferences, instanceNum):
        import time
        if not self.session:
            self.session = self.WorkerSession(job)

        blenderFile = job.attributeGetString(manager.resolveMappingToJob(self.getID(), "BLENDERFILE"))
        renderCmd = "-b \"" + blenderFile + "\""

        renderOutpath = job.attributeGetString(manager.resolveMappingToJob(self.getID(), "BLENDEROUTPUT"))
        renderOutFilename = job.attributeGetString(manager.resolveMappingToJob(self.getID(), "BLENDEROUTPUTFILE"))

        if renderOutFilename:
            renderOutpath = os.path.join(renderOutpath, renderOutFilename)

        if renderOutpath.find("#") == -1:
            sceneFile = os.path.basename(blenderFile)
            renderOutpath = os.path.join(renderOutpath, os.path.splitext(sceneFile)[0] + "####")
            self.session.muster_log(renderOutpath)
        renderCmd += " -o \"" + renderOutpath + "\""
        renderCmd += " " + job.attributeGetString("ADD_FLAGS")
        renderCmd += " -s " + '%.0f' % chunk.getStartFrame()
        renderCmd += " -e " + '%.0f' % chunk.getEndFrame()
        renderCmd += " -j " + '%.0f' % chunk.getByFrame()
        renderCmd += " -a"
        return renderCmd

    def onBuildAdditionalParameters(self, attributes):
        renderCmd = ""
        if (attributes.isEnabled("CUSTOM_FLAGS")):
            renderCmd += attributes.getString("CUSTOM_FLAGS")
        return renderCmd

    def onGetApplicationStartingFolder(self, job, chunk, clientTemplatePreferences, pathOut):
        import tempfile
        pathOut.setString(tempfile.gettempdir())
        return MTemplateAPI.MTemplateError()

    def to_seconds(self, timestr):
        seconds = 0
        for part in timestr.split(':'):
            seconds = seconds * 60 + int(part)
        return seconds

    def onCheckForSubframeProgress(self, job, chunk, line, progressOut):
        result = re.search("Fra:(\\d+).*Time:(.*)\\..*Remaining:(.*)\\..*Mem", line)
        if result != None:
            frame = result.group(1)
            elapsed = self.to_seconds(result.group(2))
            remaining = self.to_seconds(result.group(3))
            total = elapsed + remaining;
            percent = elapsed / total * 100
            progressOut.setString(str(percent))
            return 1
        return 0

    def onCheckForSubframeAdvancingString(self, job, chunk, line):
        result = re.search(".*Saved:.*", line)
        if result != None:
            return 1
        return 0

    def onCheckForFramesMask(self, job, chunk, line, prefixOut):
        result = re.search("Saved: '(.*)'.*", line)
        if result != None:
            maskedFile = MClientAPI.GetSequenceMask(result.group(1))
            if maskedFile:
                prefixOut.setString(maskedFile)
                return 1
        return 0

    def onCheckForFramesMaskForLayer(self, job, chunk, line, prefixOut, layerOut):
        return 0

    def onGetFlagForRenderLayers(self, job, layers):
        return ""

    def onCheckLogLine(self, job, chunk, clientTemplatePreferences, line, lineNum, warnings, errors, silencedWarnings,
                       silencedErrors):
        return MTemplateAPI.MTemplateError()

    def onCheckLog(self, job, chunk, clientTemplatePreferences, log, warnings, errors, silencedWarnings,
                   silencedErrors):
        lines = log.split("\n")
        goodShutdown = -1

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
                if val.lower().find("blender quit") >= 0: goodShutdown = val.lower().find("blender quit")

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

        if goodShutdown < 0:
            return MTemplateAPI.MTemplateError(3, "Missing \"Blender quit\" keyword. Batch render may have crashed",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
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
        if exitCode != 0:
            return MTemplateAPI.MTemplateError(exitCode, "Exit code %d different from expected 0 value" % exitCode,
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)

        return MTemplateAPI.MTemplateError()

    def onApplicationFinder(self, moduleRegExp, moduleTag):
        ''' Search blender '''
        moduleTag.setString("Blender")
        platform = MClientAPI.GetPlatform()
        if platform == MClientAPI.kPlatformWindows:
            moduleRegExp.setString("blender.exe")
        elif platform == MClientAPI.kPlatformOSX:
            moduleRegExp.setString("blender")
        elif platform == MClientAPI.kPlatformLinux:
            moduleRegExp.setString("blender")
        return MTemplateAPI.kTemplateScanModule

    def onFindApplication(self, basePath, clientTemplatePreferences):
        pass

    def onModuleFound(self, moduleExec, modulePath, clientTemplatePreferences):
        platform = MClientAPI.GetPlatform()
        basePath = modulePath.getString()
        if platform == MClientAPI.kPlatformWindows:
            clientTemplatePreferences["BLENDERHOME"] = basePath
        elif platform == MClientAPI.kPlatformOSX:
            clientTemplatePreferences["BLENDERHOME"] = basePath;
        elif platform == MClientAPI.kPlatformLinux:
            clientTemplatePreferences["BLENDERHOME"] = basePath;
        return 1


''' Create an instance of the template class and install it into the template manager context '''
template = SmksBlenderTemplate()
manager.installPyTemplate(template)

