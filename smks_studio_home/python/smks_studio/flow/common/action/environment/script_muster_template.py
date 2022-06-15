''' Muster 8 Generic script template class '''

''' Import Muster base modules '''
import MClientAPI
import MTemplateAPI

''' Import Python base lib modules '''
import os.path
import re

''' Get the template manager singleton '''
manager = MTemplateAPI.MManager.getUniqueClass()

''' Define a new class derived from MTemplateAPI.MTemplate base class , override required methods '''


class PythonTemplate(MTemplateAPI.MTemplate):
    def __init__(self):
        MTemplateAPI.MTemplate.__init__(self)
        self.setID(73)
        self.setName("Python script")
        self.setIconFilename("python.png")
        self.setDescription("Single node Python script")
        self.setTemplateLogic(MTemplateAPI.kTemplateSingleCommand)
        self.setDefaultPriority(1)
        self.setDefaultPools("")
        self.setDefaultExcludedPools("")
        self.setMaximumLicenses(0)
        self.setEnableAdditionalFlagsField(True)

        ''' Submission form items allocation '''
        scriptFile = MTemplateAPI.MTemplateItemFile("SCRIPTFILE", "Script file",
                                                    "Specifies the shell script file to execute", "", 0, 1, 1, "*")
        scriptFlags = MTemplateAPI.MTemplateItemString("SCRIPTFLAGS", "Flags", "Specifies the flags for the script", "",
                                                       0, 0, 0);
        self.addSubmissionItem(scriptFile)
        self.addSubmissionItem(scriptFlags)

        ''' items mapping to Muster default tags '''
        self.addMapping("SCRIPTFILE", "job_file")

        ''' Windows support '''
        self.platformWindows.setPlatformEnabled(True)
        self.platformWindows.setEnableErrorCheck(True)
        self.platformWindows.setEnabledByDefault(True)
        self.platformWindows.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("PYTHONCMD", "Python interpreter executable",
                                                         "Specifies the windows Python executable",
                                                         "I:/bin/Python3KBR/python.exe", 0, 0, 1, "*.*")
        self.platformWindows.addClientConfigurationItem(applicationPath)
        """
        ''' OSX support '''
        self.platformOSX.setPlatformEnabled(True)
        self.platformOSX.setEnableErrorCheck(True)
        self.platformOSX.setEnabledByDefault(True)
        self.platformOSX.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("PYTHONCMD", "Python interpreter executable",
                                                         "Specifies the OS X Python executable",
                                                         "/usr/local/bin/python27", 0, 0, 1, "*")
        self.platformOSX.addClientConfigurationItem(applicationPath)

        ''' Linux support '''
        self.platformLinux.setPlatformEnabled(True)
        self.platformLinux.setEnableErrorCheck(True)
        self.platformLinux.setEnabledByDefault(True)
        self.platformLinux.setDetectionLogic(MTemplateAPI.kProcessDirect)

        applicationPath = MTemplateAPI.MTemplateItemFile("PYTHONCMD", "Python interpreter executable",
                                                         "Specifies the Linux Python executable",
                                                         "/usr/local/bin/python27", 0, 0, 1, "*")
        self.platformLinux.addClientConfigurationItem(applicationPath)
        """
    ''' virtual functions overrides '''

    def onBuildCommandLine(self, platform, job, chunk, clientTemplatePreferences, instanceNum):
        renderCmd = ""

        renderCmd += job.attributeGetString(manager.resolveMappingToJob(self.getID(), "SCRIPTFILE")) + " "
        renderCmd += job.attributeGetString(manager.resolveMappingToJob(self.getID(), "SCRIPTFLAGS"))

        addFlags = job.attributeGetString("ADD_FLAGS")
        if len(addFlags) > 0:
            renderCmd += " " + addFlags
        return renderCmd

    def onGetApplicationPath(self, job, chunk, clientTemplatePreferences, pathOut):
        python_dir = os.environ.get("PYTHONDIR")
        if not python_dir or not os.path.isdir(python_dir):
            python_dir = "I:/bin/Python3KBR"
        python_path = "{}/python.exe".format(python_dir)
        pathOut.setString(python_path)
        return MTemplateAPI.MTemplateError()

    def onGetApplicationStartingFolder(self, job, chunk, clientTemplatePreferences, pathOut):
        scriptPath = os.path.dirname(os.path.abspath(clientTemplatePreferences['PYTHONCMD']))
        if job.attributeIsEnabled(manager.resolveMappingToJob(self.getID(), "SCRIPTFILE")):
            scriptPath = job.attributeGetString(manager.resolveMappingToJob(self.getID(), "SCRIPTFILE"))
            scriptPath = os.path.dirname(os.path.abspath(scriptPath))
        pathOut.setString(scriptPath)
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
        if exitCode != 0:
            return MTemplateAPI.MTemplateError(exitCode, "%d Exit code different from expected 0 value" % exitCode,
                                               MTemplateAPI.MTemplateError.kTemplateErrorTypeWarning)
        return MTemplateAPI.MTemplateError()

    def onApplicationFinder(self, moduleRegExp, moduleTag):
        ''' Search nuke '''
        moduleTag.setString("Python")
        platform = MClientAPI.GetPlatform()
        moduleRegExp.setString("python[0-9]\.[0-9]")
        return MTemplateAPI.kTemplateScanModule

    def onFindApplication(self, basePath, clientTemplatePreferences):
        pass

    def onModuleFound(self, moduleExec, modulePath, clientTemplatePreferences):
        platform = MClientAPI.GetPlatform()
        basePath = modulePath.getString()
        baseModule = moduleExec.getString()
        clientTemplatePreferences["PYTHONCMD"] = os.path.join(basePath, baseModule)
        return 1

    def onBuildEnvironment(self, job, chunk, clientTemplatePreferences, existingEnvironment):

        environment = existingEnvironment

        python_path = "P:/DEV/dev/smks_studio_muster_test/smks_studio_home/python"

        environment.setValue('PYTHONPATH', python_path)

        return environment


''' Create an instance of the template class and install it into the template manager context '''
template = PythonTemplate()
manager.installPyTemplate(template)
