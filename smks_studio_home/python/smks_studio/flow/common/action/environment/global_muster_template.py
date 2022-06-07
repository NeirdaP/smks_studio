''' Muster 8 Global unique template class '''

''' Import Muster base modules '''
import MClientAPI
import MTemplateAPI

''' Import Python base lib modules '''
import os.path
import sys
import time
import os

try:
    from imp import reload
except ImportError:
    from importlib import reload, import_module
else:
    def import_module(module_name):
        __import__(module_name)
        return sys.modules[module_name]

''' Get the template manager singleton '''
manager = MTemplateAPI.MManager.getUniqueClass()

SMKS_PYTHON_PATH = r"C:\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON_DIR = r"I:\bin\PythonMuster"
LOCAL_PYTHON_DIR = r"C:\software\PythonMuster"


def log(message, reset=False):
    if not isinstance(message, str):
        message = str(message)
    if not os.path.isdir("C:/tmp"):
        return
    with open("C:/tmp/muster_debug.log", 'w' if reset else 'a') as fp:
        fp.writelines([message, '\n'])


log(r"M:\KABARET_PROJECTS\CoC")
log(os.path.isdir(r"M:\KABARET_PROJECTS\CoC"))

log(r"M:\DEV")
log(os.path.isdir(r"M:\DEV"))

log(r"P:\DEV")
log(os.path.isdir(r"P:\DEV"))

log(r"P:\KABARET_PROJECTS")
log(os.path.isdir(r"P:\KABARET_PROJECTS"))

log(r"M:\\")
log(os.path.isdir(r"M:\\"))


def muster_install_python_environment(job=None):
    """
    install python environment to run kabaret and add smks_studio to modules path
    :param MClientAPI.MJob job:
    :return: smks_studio path
    """
    if not os.getenv("VIRTUAL_ENV") or 'maya_env' not in ''.join(sys.path):  # if virtualenv has not been already installed
        # get python directory and use maya_env virtualenv (without qt)
        virtual_env_path = os.path.join(LOCAL_PYTHON_DIR, "maya_env", "Scripts")
        if not os.path.isdir(virtual_env_path):
            virtual_env_path = os.path.join(DEFAULT_PYTHON_DIR, "maya_env", "Scripts")

        # activate_this is a python script coming from virtualenv which activate the environment
        activate_this = os.path.join(virtual_env_path, "activate_this.py")
        if not os.path.isfile(activate_this):
            log("Cannot find %s !" % activate_this)
            return ""

        exec(open(activate_this).read(), {'__file__': activate_this})

    # install smks_studio path, if the job attribute SMKS_PYTHON_PATH is activated, then use it for
    # the installation --> useful for debugging
    smks_path = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
    if not os.path.isdir(smks_path):
        smks_path = r"C:\smks_studio\smks_studio_home\python"

    if job and job.attributeIsEnabled("SMKS_PYTHON_PATH"):
        if os.path.isdir(job.attributeGetString("SMKS_PYTHON_PATH")):
            smks_path = job.attributeGetString("SMKS_PYTHON_PATH")
        for path in list(sys.path):
            if 'smks_studio' in path:
                sys.path.remove(path)

    for module in sorted(sys.modules, key=lambda x: len(x.split('.')), reverse=True):
        if 'smks_' in module:
            del sys.modules[module]
    log(smks_path)
    sys.path.append(smks_path)
    return smks_path


class GlobalTemplate(MTemplateAPI.MTemplate):
    def __init__(self):
        MTemplateAPI.MTemplate.__init__(self)

        smks_path = muster_install_python_environment()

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
                self.muster_log(smks_path.replace(" ", "_"))

            def _create_actors(self):
                self._flow = WorkerFlow(self)

            def _on_cluster_connected(self):
                self._flow.on_session_connected()

            def get_flow_object(self, oid, job=None):
                muster_install_python_environment(job=job)
                try:
                    return self._flow.get_object(oid)
                except:
                    self._flow.flush_projects()
                    muster_install_python_environment(job=job)
                    try:
                        return self._flow.get_object(oid)
                    except:
                        import traceback
                        log(traceback.format_exc(), reset=True)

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
                log_folder = r'C:\system\MUSTER\%s\%s' % (
                job_name.strip().replace(':', ''), platform.node())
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
                smks_path = muster_install_python_environment(job=job)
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

        self.setID(0)
        self.setName("Global")
        self.setDescription("The unique global template")
        self._last_render = 0
        self._last_template = ''

    def onClientConnected(self, node):
        pass

    def onClientDisconnected(self, node):
        pass

    def onClientDisconnectedByHeartbeath(self, node):
        pass

    def onClientStatusChanged(self, node):
        pass

    def onValidateJobSubmission(self, job, err):
        return 1

    def onDeleteJob(self, job):
        pass

    def onSubmitJob(self, job):
        pass

    def onReinitJob(self, job):
        pass

    def onEditJob(self, job):
        pass

    def onJobPropertiesChanged(self, job):
        pass

    def onChunkStart(self, job, chunk, clientTemplatePreferences, instanceNum):
        return MTemplateAPI.MTemplateError()

    def onChunkEnd(self, job, chunk, clientTemplatePreferences, instanceNum):
        # WARNING: STEEVE
        import time
        # store the end time to know when how many time to sleep
        template = manager.getTemplate(job.getTemplateID())
        self._last_template = str(template.getName()).lower()
        self._last_render = time.time()
        # with open(r"I:\test_steeve_muster.log", 'a') as f:
        #    f.write("END " + self._last_template + " " + str(time.time()) + " " + "\n")
        return MTemplateAPI.MTemplateError()

    def onJobStart(self, job):
        import subprocess
        import json

        start_callback = job.attributeGetString("START_CALLBACK_OID")
        if not start_callback:
            return MTemplateAPI.MTemplateError()

        smks_path = muster_install_python_environment(job)
        python_env = os.environ.copy()
        python_env["PYTHONPATH"] = smks_path
        cluster_args = job.attributeGetString("KABARET_CLUSTER_ARGS")
        cluster_args = json.loads(cluster_args)
        python_env.update(dict(
            KABARET_HOST=cluster_args[0],
            KABARET_PORT=cluster_args[1],
            KABARET_CLUSTER_NAME=cluster_args[2],
            KABARET_DB=cluster_args[3],
            KABARET_PASS=cluster_args[4] if len(cluster_args) > 4 else "",
        ))

        python2dir = "C:/software/PythonKBR"
        if not os.path.isdir(python2dir):
            python2dir = "I:/bin/PythonKBR"
        log("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
        log(python_env)
        log(smks_path)
        subprocess.Popen([
            "{}/{}".format(python2dir, "python"), "-m",
            "smks_studio.bash.execute_flow_method",
            "{}".format(start_callback), json.dumps([job.getJobId()])
        ], env=python_env)

        return MTemplateAPI.MTemplateError()

    def onJobCompleted(self, job):
        pass

    def onDispatcherIdling(self):
        pass

    def onClientIdling(self):
        pass

    def onCustomNodeMessage(self, nodeId, message):
        pass

    def onCheckClientAvailability(self):
        import time
        # Make a delay between two render, use _last_render to know if we can let this machine rerun

        # with open(r"I:\test_steeve_muster.log", 'a') as f:
        #     f.write("AVAILABILITY %s %s %s\n" % (self._last_template, str(self._last_render), str(time.time())))
        if 'blender' in self._last_template and time.time() - self._last_render < 10:
            return MTemplateAPI.kTemplateFunctionFailed
        return MTemplateAPI.kTemplateFunctionDoDefault

    def onInstanceOverrideImpersonationUser(self, job, chunk, clientTemplatePreferences,
                                            usernameOut, passwordOut):
        return MTemplateAPI.kTemplateFunctionDoDefault

    def onDispatcherOverrideImpersonationUser(self, job, chunk, usernameOut, passwordOut):
        return MTemplateAPI.kTemplateFunctionDoDefault

    def onChunkSubmitted(self, job, chunk, instanceId):
        return MTemplateAPI.MTemplateError()

    def onChunkCompleted(self, job, chunk, instanceId):
        return MTemplateAPI.MTemplateError()

    def onChunkRequeued(self, job, chunk):
        return MTemplateAPI.MTemplateError()

    def loadMailingCss(self):
        # Source the css from the installation path

        normalizeCss = mailingCss = ""
        normalizeCssPath = os.path.join(MClientAPI.GetLibraryPath(), "htdocs", "css",
                                        "normalize.css")
        mailingCssPath = os.path.join(MClientAPI.GetLibraryPath(), "htdocs", "css", "mailing.css")

        with open(normalizeCssPath, 'r') as normalizeFile:
            normalizeCss = normalizeFile.read()

        with open(mailingCssPath, 'r') as mailingFile:
            mailingCss = mailingFile.read()

        return normalizeCss + mailingCss

    def makeFooter(self):
        out = "<div class='footer'></div><div><img  class='footerLogo' src='https://www.vvertex.com/external/vvertex.png'></div>"
        return out

    def makeHeader(self):
        out = "<h1><img class='headerLogo' src='https://www.vvertex.com/external/logo.png'>"
        out += "Muster notification</h1>"
        return out

    def onMailConfigurationsChanged(self, message, subjectOut, htmlOut, plainOut):
        css = self.loadMailingCss()

        out = "<html><head><title>Muster - Configurations changed</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += message
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - Configurations changed"
        subjectOut.setString(out)

        return True

    def onMailSoftRestarts(self, message, subjectOut, htmlOut, plainOut):
        css = self.loadMailingCss()

        out = "<html><head><title>Muster -Soft restart event</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += message
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - Soft restart event"
        subjectOut.setString(out)

        return True

    def onMailEngineStatus(self, state, subjectOut, htmlOut, plainOut):
        css = self.loadMailingCss()

        out = "<html><head><title>Muster - Dispatcher engine status change</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        if state:
            out += "Dispatcher selection engine changed to active state!"
        else:
            out += "Dispatcher selection engine changed to disabled state!"
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        if (state):
            out = "Muster -  Dispatcher selection engine changed to active state!"
        else:
            out = "Muster -  Dispatcher selection engine changed to disabled state!"
        subjectOut.setString(out)

        return True

    def onMailExclusionListEvent(self, message, subjectOut, htmlOut, plainOut):
        css = self.loadMailingCss()

        out = "<html><head><title>Muster - Exclusion lists event</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += message
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster -  Exclusion lists event"
        subjectOut.setString(out)

        return True

    def onMailJobStart(self, job, subjectOut, htmlOut, plainOut):
        css = self.loadMailingCss()
        statusText = "successfully"
        statusImage = "https://www.vvertex.com/external/completed.png"

        out = "<html><head><title>Muster - Processing of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " started</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += "<img class='headerLogo' src='" + statusImage + "'>"
        out += "Job " + job.getName() + "(" + str(job.getJobId()) + ") started on "
        out += time.ctime(job.getStartTime())
        out += "."
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - Job " + job.getName() + "(" + str(job.getJobId()) + ") started processing"
        subjectOut.setString(out)

        return True

    def onMailChunkStart(self, job, chunk, node, subjectOut, htmlOut, plainOut):
        # Source the css from the installation path
        css = self.loadMailingCss()
        statusText = "successfully"
        statusImage = "https://www.vvertex.com/external/completed.png"

        out = "<html><head><title>Muster - Processing of chunk " + str(
            chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " started by " + node.getInstanceName() + "(" + str(
            node.getNodeId()) + ")</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += "<img class='headerLogo' src='" + statusImage + "'>"
        out += "Chunk " + str(chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ") started on "
        out += time.ctime(chunk.getStartTime())
        out += " by " + node.getInstanceName() + "(" + str(node.getNodeId()) + ")."
        out += "</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - ";
        out += "Chunk " + str(chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " started processing by " + node.getInstanceName() + "(" + str(
            node.getNodeId()) + ")"
        subjectOut.setString(out)

        return True

    def onMailJobCompleted(self, job, framesHaveBeenRequeued, subjectOut, htmlOut, plainOut):
        # Source the css from the installation path
        css = self.loadMailingCss()
        statusText = "successfully"
        statusImage = "https://www.vvertex.com/external/completed.png"

        if job.getStatus() == MClientAPI.MJob.kJobStatusCompletedWithWarnings:
            statusText = " with warnings"
            statusImage = "https://www.vvertex.com/external/completedw.png"
        elif job.getStatus() == MClientAPI.MJob.kJobStatusCompletedWithErrors:
            statusText = " with errors"
            statusImage = "https://www.vvertex.com/external/completede.png"

        out = "<html><head><title>Muster - Processing of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " completed</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += "<img class='headerLogo' src='" + statusImage + "'>"
        out += "Job " + job.getName() + "(" + str(job.getJobId()) + ") started on "
        out += time.ctime(job.getStartTime())
        out += " completed "
        out += statusText
        out += " on "
        out += time.ctime(job.getEndTime())
        out += ". Job processing toke " + job.getTotalTime() + "."
        out += "</p>"
        if framesHaveBeenRequeued:
            out += "<p>Automatic frames check reported rescheduled missing frames!</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - Job " + job.getName() + "(" + str(job.getJobId()) + ") completed"
        if job.getStatus() == MClientAPI.MJob.kJobStatusCompletedWithWarnings:
            out += " with warnings!"
        elif job.getStatus() == MClientAPI.MJob.kJobStatusCompletedWithErrors:
            out += " with errors!"
        subjectOut.setString(out)

        return True

    def onMailChunkCompleted(self, job, chunk, node, chunkHasBeenRequeued, chunkHasMissingFrames,
                             subjectOut, htmlOut, plainOut):
        # Source the css from the installation path
        css = self.loadMailingCss()
        statusText = "successfully"
        statusImage = "https://www.vvertex.com/external/completed.png"

        if chunk.getStatus() == MClientAPI.MChunk.kChunkStatusWarning:
            statusText = " with warnings"
            statusImage = "https://www.vvertex.com/external/completedw.png"
        elif chunk.getStatus() == MClientAPI.MChunk.kChunkStatusError:
            statusText = " with errors"
            statusImage = "https://www.vvertex.com/external/completede.png"

        out = "<html><head><title>Muster - Processing of chunk " + str(
            chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " completed by " + node.getInstanceName() + "(" + str(
            node.getNodeId()) + ")</title>"
        out += "<style>" + css + "</style></head>"
        out += "<body>"
        out += self.makeHeader()
        out += "<p>"
        out += "<img class='headerLogo' src='" + statusImage + "'>"
        out += "Chunk " + str(chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ") started on "
        out += time.ctime(chunk.getStartTime())
        out += " completed "
        out += statusText
        out += " on "
        out += time.ctime(chunk.getEndTime())
        out += " by " + node.getInstanceName() + "(" + str(
            node.getNodeId()) + "). Chunk processing toke " + str(
            chunk.getElapsed()) + " seconds to complete."
        out += "</p>"
        if chunkHasMissingFrames:
            out += "<p>Chunk has been automatically requeued due to missing frames!</p>"
        elif chunkHasBeenRequeued:
            out += "<p>Chunk has been automatically requeued due to settings!</p>"
        out += self.makeFooter()
        out += "</body></html>"
        htmlOut.setString(out)

        out = "Muster - ";
        if chunkHasMissingFrames or chunkHasBeenRequeued:
            out += "(Requeued)"
        out += "Chunk " + str(chunk.getChunkId()) + " of job " + job.getName() + "(" + str(
            job.getJobId()) + ")" + " completed by " + node.getInstanceName() + "(" + str(
            node.getNodeId()) + ")"
        if chunk.getStatus() == MClientAPI.MChunk.kChunkStatusWarning:
            out += " with warnings!"
        elif chunk.getStatus() == MClientAPI.MChunk.kChunkStatusError:
            out += " with errors!"
        subjectOut.setString(out)

        return True

    def onMailSendLogs(self, logs, subjectOut, htmlOut, plainOut):
        numOfLogs = len(logs)
        if numOfLogs > 2:
            oldestLog = logs[0]
            newestLog = logs[numOfLogs - 1]

            collectionStartTime = oldestLog.getTime()
            collectionEndTime = newestLog.getTime()

            subject = "Muster - Dump of logs between " + time.ctime(
                collectionStartTime) + " and " + time.ctime(collectionEndTime)
            subjectOut.setString(subject)

            # Source the css from the installation path
            css = self.loadMailingCss()

            html = "<html><head><title>Muster - Dump of logs between " + time.ctime(
                collectionStartTime) + " and " + time.ctime(collectionEndTime)
            html += "</title>";
            html += "<style>" + css + "</style></head>"
            html += "<body>"
            html += "<h1><img class='headerLogo' src='https://www.vvertex.com/external/logo.png'>Muster - Dump of logs between " + time.ctime(
                collectionStartTime) + " and " + time.ctime(
                collectionEndTime) + " </h1><table class='logTable'>"
            html += "<tr class='logTableHeader'><td>Time</td><td>Description</td><td>User</td><td>IP</td><td>Host</td></tr>"
            for item in logs:
                cssclass = "logRowSourceSystem"
                if (item.getType() == MClientAPI.MLog.kLogSourceSystem):
                    cssclass = "logRowSourceSystem"
                elif (item.getType() == MClientAPI.MLog.kLogSourceUser):
                    cssclass = "logRowSoucerUser"
                elif (item.getType() == MClientAPI.MLog.kLogSourceInstanceWithSuccess):
                    cssclass = "logRowInstanceSuccess"
                elif (item.getType() == MClientAPI.MLog.kLogSourceInstanceWithFailure):
                    cssclass = "logRowInstanceFailure"

                html += "<tr class='" + cssclass + "'>"
                html += "<td>" + time.ctime(item.getTime()) + "</td>"
                html += "<td>" + item.getDescription() + "</td>"
                html += "<td>" + item.getUser() + "</td>"
                html += "<td>" + item.getSourceIp() + "</td>"
                html += "<td>" + item.getSourceHost() + "</td>"
                html += "</tr>"
            html += "</table>"
            html += self.makeFooter()
            html += "</body></html>"
            htmlOut.setString(html)

        return True

    def onJobEnd(self, job):
        import subprocess
        import json
        end_callback = job.attributeGetString("END_CALLBACK_OID")
        if not end_callback:
            return MTemplateAPI.MTemplateError()
        smks_path = muster_install_python_environment(job)
        python_env = os.environ.copy()
        python_env["PYTHONPATH"] = smks_path
        cluster_args = job.attributeGetString("KABARET_CLUSTER_ARGS")
        cluster_args = json.loads(cluster_args)

        python_env.update(dict(
            KABARET_HOST=cluster_args[0],
            KABARET_PORT=cluster_args[1],
            KABARET_CLUSTER_NAME=cluster_args[2],
            KABARET_DB=cluster_args[3],
            KABARET_PASS=cluster_args[4] if len(cluster_args) > 4 else "",
        ))

        log(r"M:\KABARET_PROJECTS\CoC")
        log(os.path.isdir(r"M:\KABARET_PROJECTS\CoC"))
        log(smks_path)
        log(end_callback)

        python2dir = os.getenv("PYTHON2DIR", "C:/software/PythonKBR")
        if not os.path.isdir(python2dir):
            python2dir = "I:/bin/PythonKBR"
        subprocess.Popen([
            "{}/{}".format(python2dir, "python"), "-m",
            "smks_studio.bash.execute_flow_method",
            "{}".format(end_callback), json.dumps([job.getJobId()])
        ], env=python_env, cwd=os.path.expanduser("~"))

        return MTemplateAPI.MTemplateError()


''' Create an instance of the template class and install it into the template manager context '''
template = GlobalTemplate()
manager.installPyTemplate(template)
