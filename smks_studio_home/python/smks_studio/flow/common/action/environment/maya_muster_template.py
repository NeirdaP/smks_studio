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
class KabaretTemplate(MTemplateAPI.MTemplate):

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
                log_folder = r'L:\__TEMP__\fire\muster\%s\%s' % (job_name, platform.node())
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

            def get_executable(self, job):
                # execute the script
                self.env_oid = job.attributeGetString("ENV_OID")
                self.env = self.get_actor('Flow').get_object(self.env_oid)
                try:
                    executable = os.path.abspath(os.path.join(self.env.install_path.get(), 'bin', 'render.exe'))
                    self.muster_log(executable, job)
                    self.muster_log(smks_path)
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
        self.setID(2048)
        self.setName("SMKS Maya")
        self.setIconFilename("maya.png")
        self.setDescription("Kabaret Render Manager")
        self.setTemplateLogic(MTemplateAPI.kTemplateMultiframe)
        self.setDefaultPriority(1)
        self.setDefaultPools("")
        self.setDefaultExcludedPools("")
        self.setMaximumLicenses(0)
        self.setLicensesGroup("Maya-vray-licensing")
        self.setDelayGroup("Maya")
        self.setDelay(0)
        self.setEnableAdditionalFlagsField(1)

        ''' Multiframe template specific settings '''
        self.multiframe.setEnableFrameCheck(True)
        self.multiframe.setEnableMovieAssembler(True)
        self.multiframe.setCanProvideFramesMask(True)
        self.multiframe.setSupportsRenderLayerFlag(False)

        ''' Submission form items allocation '''
        mayaFile = MTemplateAPI.MTemplateItemFile("MAYAFILENAME","Maya scene file name","Specifies the maya scene file to render","",0,1,1,"*.ma;*.mb")
        mayaProject = MTemplateAPI.MTemplateItemFolder("MAYAPROJECTPATH","Project directory","Specifies the maya project path","",0,1,1)
        mayaRenderPath = MTemplateAPI.MTemplateItemFolder("MAYADESTINATION","Frames destination","Specifies the frames destination","",1,1,1)
        mayaFrames = MTemplateAPI.MTemplateItemFramesRange("MAYAFRAMES","Frames","Specifies the frames ranges for the rendering job in the 1-10x1s1n1,... form","1-10",0,0,1)
        processorUsage = MTemplateAPI.MTemplateItemString("RENDERTHREADS","Rendering threads","Specify the number of rendering threads","0",1,0,1)
        mayaAbortRender = MTemplateAPI.MTemplateItemYesNo("ABORTRENDER","Abort on log","Immediately abort the rendering if an error string is found during log output",0,0,0,1)

        self.addSubmissionItem(mayaFile)
        self.addSubmissionItem(mayaProject)
        self.addSubmissionItem(mayaRenderPath)
        self.addSubmissionItem(mayaFrames)
        self.addSubmissionItem(mayaAbortRender)
        self.addSubmissionItem(processorUsage)

        ''' items mapping to Muster default tags '''
        self.addMapping("MAYAFRAMES", "frames_range")
        self.addMapping("MAYAFILENAME", "job_file")
        self.addMapping("MAYAPROJECTPATH", "job_project")
        self.addMapping("MAYADESTINATION", "output_folder")

        ''' Additional flags '''
        preRenderMel = MTemplateAPI.MTemplateItemString("PRE_RENDER_MEL", "Pre-render mel",
                                                        "Mel code executed before rendering", "", 1, 0, 0)
        postRenderMel = MTemplateAPI.MTemplateItemString("POST_RENDER_MEL", "Post-render mel",
                                                         "Mel code executed after rendering", "", 1, 0, 0)
        preLayerMel = MTemplateAPI.MTemplateItemString("PRE_LAYER_MEL", "Pre-layer mel",
                                                       "Mel code executed before each render layer", "", 1, 0, 0)
        postLayerMel = MTemplateAPI.MTemplateItemString("POST_LAYER_MEL", "Post-layer mel",
                                                        "Mel code executed after each render layer", "", 1, 0, 0)
        preFrameMel = MTemplateAPI.MTemplateItemString("PRE_FRAME_MEL", "Pre-frame mel",
                                                       "Mel code executed before each frame", "", 1, 0, 0)
        postFrameMel = MTemplateAPI.MTemplateItemString("POST_FRAME_MEL", "Post-frame mel",
                                                        "Mel code executed after each frame", "", 1, 0, 0)
        self.addSubmissionAdditionalItem("Mel callbacks", preRenderMel)
        self.addSubmissionAdditionalItem("Mel callbacks", postRenderMel)
        self.addSubmissionAdditionalItem("Mel callbacks", preLayerMel)
        self.addSubmissionAdditionalItem("Mel callbacks", postLayerMel)
        self.addSubmissionAdditionalItem("Mel callbacks", preFrameMel)
        self.addSubmissionAdditionalItem("Mel callbacks", postFrameMel)

        separateLayers = MTemplateAPI.MTemplateItemString("SEPARATE_LAYERS", "Separate layers",
                                                          "Render each render layer separately (boolean|name(s))", "",
                                                          1, 0, 0)
        separatePasses = MTemplateAPI.MTemplateItemString("SEPARATE_PASSES", "Separate passes",
                                                          "Render passes separately. (boolean|name(s)|all)", "", 1, 0,
                                                          0)
        selectObjects = MTemplateAPI.MTemplateItemString("SELECT_OBJECTS", "Select objects",
                                                         "Selects which objects, groups and/or sets to render", "", 1,
                                                         0, 0)
        self.addSubmissionAdditionalItem("Render Layers and Passes", separateLayers)
        self.addSubmissionAdditionalItem("Render Layers and Passes", separatePasses)
        self.addSubmissionAdditionalItem("Render Layers and Passes", selectObjects)

        cameraName = MTemplateAPI.MTemplateItemString("CAMERA_NAME", "Camera name",
                                                      "Specify which camera to be rendered", "", 1, 0, 0)
        rgbOutput = MTemplateAPI.MTemplateItemYesNo("RGB", "Rgb output", "Turn RGB output on or off", 0, 1, 0, 0)
        alpha = MTemplateAPI.MTemplateItemYesNo("ALPHA", "Alpha output", "Turn Alpha output on or off", 0, 1, 0, 0)
        depth = MTemplateAPI.MTemplateItemYesNo("DEPTH", "Depth output", "Turn Depth output on or off", 0, 1, 0, 0)
        imagePlane = MTemplateAPI.MTemplateItemYesNo("IMGPLANE", "Ignore imageplane",
                                                     "Turn off all image planes before rendering", 0, 1, 0, 0)
        percentage = MTemplateAPI.MTemplateItemString("PERCENTAGE", "Percentage",
                                                      "Renders the image using percent of the resolution", "100", 1, 0,
                                                      0)
        self.addSubmissionAdditionalItem("Camera options", cameraName)
        self.addSubmissionAdditionalItem("Camera options", rgbOutput)
        self.addSubmissionAdditionalItem("Camera options", alpha)
        self.addSubmissionAdditionalItem("Camera options", depth)
        self.addSubmissionAdditionalItem("Camera options", imagePlane)
        self.addSubmissionAdditionalItem("Camera options", percentage)

        customFlags = MTemplateAPI.MTemplateItemString("CUSTOM_FLAGS","Custom flags","Specify additional flags to concatenate to the command line","",1,0,0)
        smks_path = MTemplateAPI.MTemplateItemString("SMKS_PYTHON_PATH","smks_studio path","Specify smks_studio module path", SMKS_PYTHON_PATH,1,0,0)
        env_oid_item = MTemplateAPI.MTemplateItemString("ENV_OID", "Environment oid", "Specify the Environment oid", "0", 1, 0, 0)
        cluster_args_item = MTemplateAPI.MTemplateItemString("KABARET_CLUSTER_ARGS", "Cluster arguments",
                                                             "Specify the arguments to send to cluster", "0", 1, 0, 0)

        self.addSubmissionAdditionalItem("Custom flags",customFlags)
        self.addSubmissionItem(env_oid_item)
        self.addSubmissionItem(cluster_args_item)
        self.addSubmissionItem(smks_path)

        ''' Windows support '''
        self.platformWindows.setPlatformEnabled(1)
        self.platformWindows.setEnableErrorCheck(1)
        self.platformWindows.setEnabledByDefault(1)
        self.platformWindows.setFramesFloating(3)
        self.platformWindows.setDetectionLogic(MTemplateAPI.kProcessChild)
        self.platformWindows.setDetectionLogicProcessName("Mayabatch.exe")

        applicationPath = MTemplateAPI.MTemplateItemFile("MAYAEXECUTABLE", "Maya batch render executable",
                                                         "Path to Maya render.exe application batch render",
                                                         "C:\\software\\Autodesk\\Maya2018\\bin\\Render.exe", 0, 0, 1,
                                                         "*.exe")
        self.platformWindows.addClientConfigurationItem(applicationPath)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("MAYASTARTINGFOLDER", "Starting folder",
                                                              "Specify the starting folder for the render process",
                                                              "C:\\software\\Autodesk\\Maya2018\\bin", 0, 0, 1)
        self.platformWindows.addClientConfigurationItem(startingFolderPath)
        processorUsage = MTemplateAPI.MTemplateItemString("RENDERTHREADS", "Rendering threads",
                                                          "Specify the number of rendering threads", "0", 0, 0, 1)
        self.platformWindows.addClientConfigurationItem(processorUsage)

        vrayPath = MTemplateAPI.MTemplateItemFolder("VRAY_PATH", "Path to Vray", "Path to VRay installation folder",
                                                    "C:\\software\\Autodesk\\Maya2018\\vray", 0, 0, 1)
        vrayMayaPath = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_MAIN_x64", "VRay Maya path",
                                                        "Path to VRay Maya installation folder",
                                                        "C:\\software\\Autodesk\\Maya2018\\vray", 0, 0, 1)
        vrayOslPath = MTemplateAPI.MTemplateItemFolder("VRAY_OSL_PATH_MAYA_x64", "VRay OpenSL path",
                                                       "Path to OpenSL VRay folder",
                                                       "C:\\Program Files\\Chaos Group\\V-Ray\\Maya 2017 for x64\\opensl",
                                                       0, 0, 1)
        vrayMayaPlugins = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_PLUGINS_x64", "VRay Maya plugins path",
                                                           "Path to VRay plugins Maya installation folder",
                                                           "C:\\software\\Autodesk\\Maya2018\\vray\\vrayplugins", 0, 0,
                                                           1)
        vrayMayaTools = MTemplateAPI.MTemplateItemFolder("VRAY_TOOLS_MAYA_x64", "VRay Maya tools path",
                                                         "Path to VRay tools Maya installation folder",
                                                         "C:\\Program Files\\Chaos Group\\V-Ray\Maya 2017 for x64\\bin",
                                                         0, 0, 1)
        vrayUseSystemVariables = MTemplateAPI.MTemplateItemCombo("VRAY_SYSTEM_ENVIROMENT", "VRay environment mode",
                                                                 "Specify if Muster should use the environmental variables already configured system wide",
                                                                 "0", 0, 0, 0)
        vrayUseSystemVariables.addItem("Yes", "1")
        vrayUseSystemVariables.addItem("No", "0")

        self.platformWindows.addClientConfigurationItem(vrayUseSystemVariables)
        self.platformWindows.addClientConfigurationItem(vrayPath)
        self.platformWindows.addClientConfigurationItem(vrayMayaPath)
        self.platformWindows.addClientConfigurationItem(vrayMayaPlugins)
        self.platformWindows.addClientConfigurationItem(vrayOslPath)
        self.platformWindows.addClientConfigurationItem(vrayMayaTools)

        ''' OSX support '''
        self.platformOSX.setPlatformEnabled(1)
        self.platformOSX.setEnableErrorCheck(1)
        self.platformOSX.setEnabledByDefault(1)
        self.platformOSX.setFramesFloating(3)
        self.platformOSX.setDetectionLogic(MTemplateAPI.kProcessChild)
        self.platformOSX.setDetectionLogicProcessName("Mayabatch maya")

        applicationPath = MTemplateAPI.MTemplateItemFile("MAYAEXECUTABLE", "Maya batch render executable",
                                                         "Path to Maya render.exe application batch render",
                                                         "/Applications/Autodesk/maya2017/Maya.app/Contents/bin/Render",
                                                         0, 0, 1, "*")
        self.platformOSX.addClientConfigurationItem(applicationPath)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("MAYASTARTINGFOLDER", "Starting folder",
                                                              "Specify the starting folder for the render process",
                                                              "/Applications/Autodesk/maya2017/Maya.app/Contents/bin",
                                                              0, 0, 1)
        self.platformOSX.addClientConfigurationItem(startingFolderPath)
        processorUsage = MTemplateAPI.MTemplateItemString("RENDERTHREADS", "Rendering threads",
                                                          "Specify the number of rendering threads", "0", 0, 0, 1)

        self.platformOSX.addClientConfigurationItem(processorUsage)

        vrayPath = MTemplateAPI.MTemplateItemFolder("VRAY_PATH","Path to Vray","Path to VRay installation folder","/Applications/Autodesk/maya2013/vray",0,0,1)
        vrayMayaPath = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_MAIN_x64","VRay Maya path","Path to VRay Maya installation folder","/Applications/Autodesk/maya2017/Maya.app/Contents/vray/bin",0,0,1)
        vrayOslPath = MTemplateAPI.MTemplateItemFolder("VRAY_OSL_PATH_MAYA_x64","VRay OpenSL path","Path to OpenSL VRay folder","C:\\Program Files\\Chaos Group\\V-Ray\\Maya 2017 for x64\\opensl",0,0,1)
        vrayMayaPlugins = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_PLUGINS_x64","VRay Maya plugins path","Path to VRay plugins Maya installation folder","/Applications/Autodesk/maya2017/Maya.app/Contents/vray/vrayplugins",0,0,1)
        vrayMayaTools = MTemplateAPI.MTemplateItemFolder("VRAY_TOOLS_MAYA_x64","VRay Maya tools path","Path to VRay tools Maya installation folder","/Applications/Autodesk/maya2017/Maya.app/Contents/vray/bin",0,0,1)
        vrayUseSystemVariables = MTemplateAPI.MTemplateItemCombo("VRAY_SYSTEM_ENVIROMENT","VRay environment mode","Specify if Muster should use the environmental variables already configured system wide","0",0,0,0)
        vrayUseSystemVariables.addItem("Yes","1")
        vrayUseSystemVariables.addItem("No","0")

        self.platformOSX.addClientConfigurationItem(vrayUseSystemVariables)
        self.platformOSX.addClientConfigurationItem(vrayPath)
        self.platformOSX.addClientConfigurationItem(vrayMayaPath)
        self.platformOSX.addClientConfigurationItem(vrayMayaPlugins)
        self.platformOSX.addClientConfigurationItem(vrayOslPath)
        self.platformOSX.addClientConfigurationItem(vrayMayaTools)

        ''' Linux support '''
        self.platformLinux.setPlatformEnabled(1)
        self.platformLinux.setEnableErrorCheck(1)
        self.platformLinux.setEnabledByDefault(1)
        self.platformLinux.setFramesFloating(3)
        self.platformLinux.setDetectionLogic(MTemplateAPI.kProcessChildOfChild)
        self.platformLinux.setDetectionLogicProcessName("maya csh")
        self.platformLinux.setDetectionLogicChildProcessName("maya.bin")

        applicationPath = MTemplateAPI.MTemplateItemFile("MAYAEXECUTABLE", "Maya batch render executable",
                                                         "Path to Maya render.exe application batch render",
                                                         "/usr/autodesk/maya2017-x64/bin/Render", 0, 0, 1, "*")
        self.platformLinux.addClientConfigurationItem(applicationPath)
        startingFolderPath = MTemplateAPI.MTemplateItemFolder("MAYASTARTINGFOLDER", "Starting folder",
                                                              "Specify the starting folder for the render process",
                                                              "/usr/autodesk/maya2017-x64/bin", 0, 0, 1)
        self.platformLinux.addClientConfigurationItem(startingFolderPath)
        processorUsage = MTemplateAPI.MTemplateItemString("RENDERTHREADS", "Rendering threads",
                                                          "Specify the number of rendering threads", "0", 0, 0, 1)
        self.platformLinux.addClientConfigurationItem(processorUsage)
        vrayPath = MTemplateAPI.MTemplateItemFolder("VRAY_PATH", "Path to Vray", "Path to VRay installation folder",
                                                    "/usr/autodesk/maya2017-x64/vray", 0, 0, 1)
        vrayOslPath = MTemplateAPI.MTemplateItemFolder("VRAY_OSL_PATH_MAYA_x64", "VRay OpenSL path",
                                                       "Path to OpenSL VRay folder",
                                                       "C:\\Program Files\\Chaos Group\\V-Ray\\Maya 2017 for x64\\opensl",
                                                       0, 0, 1)
        vrayMayaPath = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_MAIN_x64", "VRay Maya path",
                                                        "Path to VRay Maya installation folder",
                                                        "/usr/autodesk/maya2017-x64/vray/bin", 0, 0, 1)
        vrayMayaPlugins = MTemplateAPI.MTemplateItemFolder("VRAY_FOR_MAYA_PLUGINS_x64", "VRay Maya plugins path",
                                                           "Path to VRay plugins Maya installation folder",
                                                           "/usr/autodesk/maya2017-x64/vray/vrayplugins", 0, 0, 1)
        vrayMayaTools = MTemplateAPI.MTemplateItemFolder("VRAY_TOOLS_MAYA_x64", "VRay Maya tools path",
                                                         "Path to VRay tools Maya installation folder",
                                                         "/usr/autodesk/maya2017-x64/vray/bin", 0, 0, 1)
        vrayUseSystemVariables = MTemplateAPI.MTemplateItemCombo("VRAY_SYSTEM_ENVIROMENT", "VRay environment mode",
                                                                 "Specify if Muster should use the environmental variables already configured system wide",
                                                                 "0", 0, 0, 0)
        vrayUseSystemVariables.addItem("Yes", "1")
        vrayUseSystemVariables.addItem("No", "0")

        self.platformLinux.addClientConfigurationItem(vrayUseSystemVariables)
        self.platformLinux.addClientConfigurationItem(vrayPath)
        self.platformLinux.addClientConfigurationItem(vrayMayaPath)
        self.platformLinux.addClientConfigurationItem(vrayMayaPlugins)
        self.platformLinux.addClientConfigurationItem(vrayOslPath)
        self.platformLinux.addClientConfigurationItem(vrayMayaTools)

        ''' virtual functions overrides '''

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

    def onFieldChanged(self, fieldName, fieldValue, fieldsToChange):
        ''' Tell Console/web server to change the value of the project path and the frames destination with the values according '''
        if fieldName == "MAYAFILENAME":
            basePath = os.path.dirname(fieldValue)
            if basePath.endswith("scenes") and len(basePath) > 6:
                separator = "/";
                if fieldValue.find("\\") != -1:
                    separator = "\\"
                projectPath = basePath[0:len(basePath) - 7]
                fieldsToChange.addEvent("MAYAPROJECTPATH", projectPath,
                                        MTemplateAPI.MTemplateItemEvent.kTemplateItemFieldsActivationNone)
                fieldsToChange.addEvent("MAYADESTINATION", projectPath + separator + "images",
                                        MTemplateAPI.MTemplateItemEvent.kTemplateItemFieldsActivationNone)

    def onBuildAdditionalParameters(self, attributes):
        renderCmd = ""
        if (attributes.isEnabled("PRE_RENDER_MEL")):
            renderCmd += "-preRender " + attributes.getString("PRE_RENDER_MEL") + " "
        if (attributes.isEnabled("POST_RENDER_MEL")):
            renderCmd += "-postRender " + attributes.getString("POST_RENDER_MEL") + " "
        if (attributes.isEnabled("PRE_LAYER_MEL")):
            renderCmd += "-preLayer " + attributes.getString("PRE_LAYER_MEL") + " "
        if (attributes.isEnabled("POST_LAYER_MEL")):
            renderCmd += "-postLayer " + attributes.getString("POST_LAYER_MEL") + " "
        if (attributes.isEnabled("PRE_FRAME_MEL")):
            renderCmd += "-preFrame " + attributes.getString("PRE_FRAME_MEL") + " "
        if (attributes.isEnabled("POST_FRAME_MEL")):
            renderCmd += "-postFrame " + attributes.getString("POST_FRAME_MEL") + " "
        if (attributes.isEnabled("SEPARATE_LAYERS")):
            renderCmd += "-rl " + attributes.getString("SEPARATE_LAYERS") + " "
        if (attributes.isEnabled("SEPARATE_PASSES")):
            renderCmd += "-rp " + attributes.getString("SEPARATE_PASSES") + " "
        if (attributes.isEnabled("SELECT_OBJECTS")):
            renderCmd += "-sel " + attributes.getString("SELECT_OBJECTS") + " "
        if (attributes.isEnabled("CAMERA_NAME")):
            renderCmd += "-cam " + attributes.getString("CAMERA_NAME") + " "
        if (attributes.isEnabled("RGB")):
            renderCmd += "-rgb " + attributes.getString("RGB") + " "
        if (attributes.isEnabled("ALPHA")):
            renderCmd += "-alpha " + attributes.getString("ALPHA") + " "
        if (attributes.isEnabled("DEPTH")):
            renderCmd += "-depth " + attributes.getString("DEPTH") + " "
        if (attributes.isEnabled("PERCENTAGE")):
            renderCmd += "-percentRes " + attributes.getString("PERCENTAGE") + " "
        if (attributes.isEnabled("IMGPLANE")):
            renderCmd += "-iip "
        if (attributes.isEnabled("CUSTOM_FLAGS")):
            renderCmd += attributes.getString("CUSTOM_FLAGS")

        return renderCmd

    def onGetApplicationPath(self, job, chunk, clientTemplatePreferences, pathOut):
        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(self.session.get_executable(job))
        return MTemplateAPI.MTemplateError()

    def onGetApplicationStartingFolder(self, job, chunk, clientTemplatePreferences, pathOut):
        if not self.session:
            self.session = self.WorkerSession(job)
        pathOut.setString(os.path.dirname(self.session.get_executable(job)))
        return MTemplateAPI.MTemplateError()

    def onCheckForSubframeAdvancingString(self, job, chunk, line):
        result = re.search(".*\sV-Ray:\sSuccessfully\swritten\simage\sfile\s.*", line)
        if result != None:
            return 1
        return 0

    def onCheckForSubframeProgress(self, job, chunk, line, progressOut):
        result = re.search(".*Estimated time remaining.*:\s(\d+)\s%.*", line)
        if result != None:
            progressOut.setString(result.group(1))
            return 1
        return 0

    def onCheckForFramesMask(self, job, chunk, line, prefixOut):
        result = re.search(".*\sV-Ray:\sSuccessfully\swritten\simage\sfile\s\"(.*)\".*", line)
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

    def onCheckLogLine(self, job, chunk, clientTemplatePreferences, line, lineNum, warnings, errors,
                       silencedWarnings, silencedErrors):
        abortRendering = job.attributeGetBool("ABORTRENDER")
        if abortRendering and line.find("Error") != -1:
            error = MTemplateAPI.MTemplateError(1, "Premature render termination. Error keyword found in the log",
                                                MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
            error.addErrorAction(MTemplateAPI.MTemplateError.kTemplateErrorAbortRender);
            return error
        if abortRendering and line.find("could not get a license") != -1:
            error = MTemplateAPI.MTemplateError(1, "Cannot find a valid license for the running renderer",
                                                MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
            error.addErrorAction(MTemplateAPI.MTemplateError.kTemplateErrorAbortRender);
            return error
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
                    marker = MClientAPI.MTextFileMarker(MClientAPI.MTextFileMarker.kFileMarkerWarning, idx,
                                                        baseWarning, length)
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
        if exitCode == 211:
            return MTemplateAPI.MTemplateError(exitCode, "Abnormal render termination",
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeError)
        if exitCode != 0:
            return MTemplateAPI.MTemplateError(exitCode, "%d Exit code different from expected 0 value" % exitCode,
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)
        return MTemplateAPI.MTemplateError()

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
        self.session.muster_log("JOB ENV: %s" % os.environ["PATH"])

        return environment

    def onBuildCommandLine(self, platform, job, chunk, clientTemplatePreferences, instanceNum):
        renderCmd = "-r vray"
        if job.attributeIsEnabled("RENDERTHREADS"):
            renderCmd += " -threads " + job.attributeGetString("RENDERTHREADS") + " "
        else:
            renderCmd += " -threads " + clientTemplatePreferences['RENDERTHREADS'] + " "
        renderCmd += " -proj \"" + job.attributeGetString(
            manager.resolveMappingToJob(self.getID(), "MAYAPROJECTPATH")) + "\""
        if job.attributeIsEnabled(manager.resolveMappingToJob(self.getID(), "MAYADESTINATION")):
            renderCmd += " -rd \"" + job.attributeGetString(
                manager.resolveMappingToJob(self.getID(), "MAYADESTINATION")) + "\""
        renderCmd += " -s " + '%.3f' % chunk.getStartFrame()
        renderCmd += " -e " + '%.3f' % chunk.getEndFrame()
        renderCmd += " -b " + '%.3f' % chunk.getByFrame()
        renderCmd += " " + job.attributeGetString("ADD_FLAGS")
        renderCmd += " \"" + job.attributeGetString(
            manager.resolveMappingToJob(self.getID(), "MAYAFILENAME")) + "\""

        environment = MClientAPI.MEnvironment(True)
        environment = self.onBuildEnvironment(job, chunk, clientTemplatePreferences, environment)
        self.make_bat(job, environment, renderCmd)
        return renderCmd

    def onApplicationFinder(self, moduleRegExp, moduleTag):
        platform = MClientAPI.GetPlatform()
        ''' Search maya.exe '''
        if platform == MClientAPI.kPlatformWindows:
            moduleRegExp.setString("mayabatch.exe")
        elif platform == MClientAPI.kPlatformOSX:
            moduleRegExp.setString("mayabatch")
        elif platform == MClientAPI.kPlatformLinux:
            moduleRegExp.setString("maya")
        moduleTag.setString("Maya")
        return MTemplateAPI.kTemplateScanModule

    def onFindApplication(self, basePath, clientTemplatePreferences):
        pass

    def onModuleFound(self, moduleExec, modulePath, clientTemplatePreferences):
        platform = MClientAPI.GetPlatform()
        basePath = modulePath.getString()
        if platform == MClientAPI.kPlatformWindows:
            clientTemplatePreferences["MAYAEXECUTABLE"] = basePath + "\\Render.exe"
            chaosGroupInstallationDirectory = "C:\\Program Files\\Chaos Group\\V-Ray\Maya 2017 for x64"
        elif platform == MClientAPI.kPlatformOSX:
            clientTemplatePreferences["MAYAEXECUTABLE"] = basePath + "/Render"
            chaosGroupInstallationDirectory = "/Applications/ChaosGroup/V-Ray/Maya2017"
        elif platform == MClientAPI.kPlatformLinux:
            clientTemplatePreferences["MAYAEXECUTABLE"] = basePath + "/Render"
            chaosGroupInstallationDirectory = "/usr/ChaosGroup/V-Ray/Maya2017-x64"

        clientTemplatePreferences["MAYASTARTINGFOLDER"] = basePath

        # remove bin directory from basePath
        basePath = basePath.replace("/bin", "")
        basePath = basePath.replace("\\bin", "")
        basePath = basePath.replace("/Maya.app/Contents", "")

        clientTemplatePreferences["VRAY_PATH"] = os.path.join(basePath, "vray", "bin")
        clientTemplatePreferences["VRAY_FOR_MAYA_MAIN_x64"] = os.path.join(basePath, "vray")
        clientTemplatePreferences["VRAY_FOR_MAYA_PLUGINS_x64"] = os.path.join(basePath, "vray", "vrayplugins")

        if "2012" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2012")
        if "2013" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2013")
        if "2014" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2014")
        if "2015" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2015")
        if "2016" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2016")
        if "2016.5" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2016.5")
        if "2017" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2017")
        if "2018" in basePath:
            chaosGroupInstallationDirectory = chaosGroupInstallationDirectory.replace("2017", "2018")

        clientTemplatePreferences["VRAY_TOOLS_MAYA_x64"] = os.path.join(chaosGroupInstallationDirectory, "bin")
        clientTemplatePreferences["VRAY_OSL_PATH_MAYA_x64"] = os.path.join(chaosGroupInstallationDirectory,
                                                                           "opensl")

        return 1


''' Create an instance of the template class and install it into the template manager context '''
template = KabaretTemplate()
manager.installPyTemplate(template)
