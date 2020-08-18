import os
import time
import tempfile
import logging

from kabaret import flow

from sfr.descriptor import Descriptor


class CloneAction(flow.Action):

    bash_mode = flow.SessionParam(True).ui(editor='bool')
    status = flow.SessionParam('Status...').ui(label='', editor='textarea', editable=False, html=True)
    publish_and_validate_after_clone = flow.SessionParam(False).ui(editor='bool')
    CANCEL, OK = "Cancel", "Grab"

    def __init__(self, parent, name):
        super(CloneAction, self).__init__(parent, name)
        self.warned = ''
        self.current_process = None

    def allow_context(self, context):
        return True

    def sources(self):
        """
        :return: File Objects to clone
        """
        raise NotImplementedError()

    def destinations(self):
        """
        :return: File Objects which will receive the cloned files [indexes correspond to those of sources()]
        """
        raise NotImplementedError()

    def replacements(self):
        """
        :return: list of tuple (original_text, replacing_text) which define which replacements should be processed
        """
        raise NotImplementedError()

    def paths(self):
        sources = self.sources()
        destinations = self.destinations()

        paths = []
        for i, source in enumerate(sources):
            destination = destinations[i]
            paths.append((source.get_valid_filename(), destination.path()))
        return paths

    def needs_dialog(self):
        self.status.set("Status:<br>\n")
        return True

    def get_buttons(self):
        self.warned = ''
        self.status.set("Status:<br>\n")
        if self.current_process:
            if self.current_process.poll() is not None:
                self.current_process = None
            else:
                self.message.set("<font color='orange'>/!\\ SFR is already opened /!\\</font>")
        else:
            self.message.set("Grab:")
        return [self.CANCEL, self.OK]

    def check_unvalidated(self):
        files = self.sources()
        vs_system = self.root().project().versioning_system()

        return [
            work
            for work in files
            if os.path.exists(work.path()) and (not vs_system.is_validated(work) or vs_system.can_publish(work))
        ]

    def make_sync_descriptor(self, replacements):
        descriptor = Descriptor()
        for original, replace in replacements:
            descriptor.add_replacement(original, replace)

        descriptor.add_entries(self.paths())
        tmp_file = tempfile.NamedTemporaryFile('w', delete=False)
        tmp_file.close()
        descriptor.save(tmp_file.name)
        return tmp_file.name

    def _publish_all(self, destinations):
        from ..organ_procs import utils

        for scene in destinations:
            if os.path.exists(scene.path()):
                dest_path = scene.path()
                why, ok = utils.publish_file(dest_path, "Publish After updating VRay attributes", False, lambda x: None)
                if not ok:
                    logging.getLogger('kabaret.organ.cloning').error("Cannot Publish %s: %s" % (dest_path, why))
                else:
                    rvs = utils.get_rvs(dest_path, lambda x: None)
                    rvs.validate_version('HEAD')

    def _after_cloning(self, sources, destinations):
        if self.publish_and_validate_after_clone.get():
            self._publish_all(destinations)

    def _handle_process_end(self, process, sources, destinations):
        if process.returncode == 0:
            self._after_cloning(sources, destinations)

    @classmethod
    def watch_process(cls, process, end_handler):
        import time
        import re

        progress_matcher = re.compile(r"Compute file (\d+)/(\d+):")
        logger = logging.getLogger('kabaret.smks_studio.cloning')

        try:
            while process and process.returncode is None:
                time.sleep(0.2)
                line = process.stdout.readline()
                while line:
                    match = progress_matcher.search(line.decode('ascii'))
                    if match:
                        progress = float(match.group(1)) / float(match.group(2))
                        logger.info('%s\nprogress:%f' % (line, 100 * progress))
                        if progress >= 1.0:
                            logger.info("Cloning Success")
                    line = line.decode("latin1")
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    print(line)
                    line = process.stdout.readline()
                process.poll()
        except (OSError, IOError, RuntimeError):
            pass
        end_handler(process)

    def launch_sfr(self, descriptor_file):
        import subprocess
        import sys
        import sfr.replacer
        import sfr.gui

        from kabaret.app.ui.gui.styles import StylesManager

        style = StylesManager.get().get_default_style()
        style = style.__module__ + "." + style.__class__.__name__
        env = os.environ.copy()
        env['PYTHONPATH'] = ';'.join(sys.path)
        if self.bash_mode.get():
            command = [sfr.replacer.__name__, descriptor_file]
        else:
            command = [sfr.gui.__name__, descriptor_file, '-s', style]
        self.current_process = subprocess.Popen([sys.executable, '-m'] + command,
                                                env=env, stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE,
                                                stderr=subprocess.STDOUT)
        return self.current_process

    def run(self, button):
        import threading

        if button == self.CANCEL:
            return

        if self.warned != self.sources():
            unvalidated = self.check_unvalidated()
            if unvalidated:
                self.status.set(
                    "Status:<br>\n" +

                    "<font color='orange'>WARNING: there are some unvalidated works</font color='orange'><br>"
                    "<font color='orange'>Only VALIDATED works are used for cloning</font color='orange'><br>"
                    "Please check:<br>\n-%s<br>\nReClick in \"Grab\" if you want to clone anyway" % '<br>\n-'.join(
                        [os.path.basename(work.filename.get()) for work in unvalidated]
                    )
                )
                self.warned = self.sources()
                return self.get_result(close=False)

        replacements = self.replacements()
        descriptor_file = self.make_sync_descriptor(replacements)
        process = self.launch_sfr(descriptor_file)
        watcher = threading.Thread(target=self.watch_process,
                                   args=(process,
                                         lambda _process, _source=self.sources(), _destinations=self.destinations():
                                            self._handle_process_end(_process, _source, _destinations)
                                         )
                                   )
        watcher.start()
        self.status.set("Status:<br>\n"+"Launch SFR...")
        time.sleep(2)
        return self.get_result()