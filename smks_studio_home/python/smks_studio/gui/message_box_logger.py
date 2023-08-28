import logging

class MessageBoxLogger(logging.Handler):

    def __init__(self, window_manager=None):
        import re

        super(MessageBoxLogger, self).__init__()
        self.window_manager = window_manager
        self.progress_finder = re.compile(r"progress:(\d*\.?\d+)")
        self.sub_progress_finder = re.compile(r"sub_progress:(\d*\.?\d+)")

    def set_window_manager(self, window_manager):
        self.window_manager = window_manager

    def message_box(self, msg, info_level, namespace):
        from smks_studio.utils.html_parse import basic_markdown_to_html
        import datetime
        match = self.progress_finder.search(msg)
        sub_match = self.sub_progress_finder.search(msg)
        if match:
            msg = msg.replace(match.group(), "")
            progress = float(match.group(1))
        else:
            msg = basic_markdown_to_html(msg)
            progress = None
        if sub_match:
            msg = msg.replace(match.group(), "")
            sub_progress = float(sub_match.group(1))
        else:
            sub_progress=None

        msg = "<small>%s</small>:<br/>%s" % (datetime.datetime.now().strftime('%b %d %Hh%M'), msg)
        self.window_manager.message_box(msg, None, progress, sub_progress, info_level, id=namespace)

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
            self.message_box(msg, record.levelno, record.name)

        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise
