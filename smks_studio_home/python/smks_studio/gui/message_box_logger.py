import logging
import traceback


class MessageBoxLogger(logging.Handler):

    def __init__(self, window_manager=None):
        import re

        super(MessageBoxLogger, self).__init__()
        self.window_manager = window_manager
        self.progress_finder = re.compile(r"\sprogress:(\d*\.?\d+)")
        self.action_finder = re.compile(r"\saction_oid:([\w/]+)")
        self.sub_progress_finder = re.compile(r"sub_progress:(\d*\.?\d+)")

    def set_window_manager(self, window_manager):
        self.window_manager = window_manager

    def message_box(self, msg, info_level, namespace, details=''):
        from smks_studio.utils.html_parse import basic_markdown_to_html
        import datetime

        if not self.window_manager:
            return

        action_oids = []
        for match in list(self.action_finder.finditer(msg)):
            msg = msg.replace(match.group(), '')
            action_oids.append(match.group(1))

        match = self.progress_finder.search(msg)
        sub_match = self.sub_progress_finder.search(msg)
        if match:
            msg = msg.replace(match.group(), "")
            progress = float(match.group(1))
        else:
            progress = None
        if sub_match:
            msg = msg.replace(match.group(), "")
            sub_progress = float(sub_match.group(1))
        else:
            sub_progress = None

        msg = basic_markdown_to_html(msg)

        msg = "<small>%s</small>:<br/>%s" % (datetime.datetime.now().strftime('%b %d %Hh%M'), msg)
        self.window_manager.message_box(
            msg, details, progress, info_level, id=namespace, action_oids=action_oids
        )

    def emit(self, record):
        import threading
        """
        Emit a record.
        """
        try:
            try:
                msg = record.message % record.args
            except:
                try:
                    msg = record.message
                except:
                    msg = self.format(record)

            if record.threadName != threading.current_thread().name:
                return
            try:
                details = str(record.details)
            except AttributeError:
                details = ""
            if not record.name:
                raise RuntimeError(msg + " " + record.name)
            if record.exc_text:
                details += "\n\n" + record.stack_info
            if record.levelno >= logging.WARNING:
                stack_trace = []
                for line in traceback.format_stack():
                    if not stack_trace and "smks_" not in line:
                        continue
                    if record.pathname in line:
                        break
                    stack_trace.append(line)
                if stack_trace:
                    details += "\n\n{}".format("\n".join(stack_trace))
            self.message_box(msg, record.levelno, namespace=record.name, details=details)

        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise
