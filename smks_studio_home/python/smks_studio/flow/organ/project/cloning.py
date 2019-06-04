import os
import time
import tempfile

from kabaret import flow

from sfr.descriptor import Descriptor


class CloneAction(flow.Action):

    status = flow.SessionParam('Status...').ui(label='', editor='textarea', editable=False, html=True)
    CANCEL, OK = "Cancel", "Grab"

    def __init__(self, parent, name):
        super(CloneAction, self).__init__(parent, name)
        self.warned = ''
        self.current_process = None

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
        return [work for work in files if work.exists.get() and (not work.is_validated() or work.locked_by.get())]

    def make_sync_descriptor(self, replacements):
        descriptor = Descriptor()
        for original, replace in replacements:
            descriptor.add_replacement(original, replace)
        sources = self.sources()
        destinations = self.destinations()

        entries = []
        for i, source in enumerate(sources):
            destination = destinations[i]
            entries.append((source.get_valid_filename(), destination.path()))

        descriptor.add_entries(entries)
        tmp_file = tempfile.NamedTemporaryFile('w', delete=False)
        tmp_file.close()
        descriptor.save(tmp_file.name)
        return tmp_file.name

    def launch_sfr(self, descriptor_file):
        import subprocess
        import sys

        from kabaret.app.ui.gui.styles import StylesManager
        style = StylesManager.get().get_default_style()
        style = style.__module__ + "." +  style.__class__.__name__
        env = os.environ.copy()
        env['PYTHONPATH'] = ';'.join(sys.path)
        self.current_process = subprocess.Popen([sys.executable, '-m', 'sfr.gui', descriptor_file, '-s', style],
                                                env=env)

    def run(self, button):
        if button == self.OK:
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

            descriptor_file = self.make_sync_descriptor(self.replacements())
            self.launch_sfr(descriptor_file)
            self.status.set("Status:<br>\n"+"Launch SFR...")
            time.sleep(2)
            return self.get_result()