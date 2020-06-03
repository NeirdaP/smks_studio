import re

from qtpy import QtWidgets, QtGui, QtCore

from .finder import ReplaceState


class FinderHighLighter(QtGui.QSyntaxHighlighter):

    def __init__(self, text_document=None):
        super(FinderHighLighter, self).__init__(text_document)

        self.default_format = QtGui.QTextCharFormat()
        font = QtGui.QFont("Monospaced", 10)
        font.setWordSpacing(2)
        self.default_format.setFont(font)
        self.default_format.setForeground(QtGui.QColor(200, 200, 200))
        self.default_format.setBackground(QtGui.QColor(30, 30, 24))

        self.original_word_format = QtGui.QTextCharFormat()
        self.original_word_format.setForeground(QtGui.QColor(250, 250, 20))
        self.original_word_format.setBackground(QtGui.QColor(170, 90, 80))

        self.replacing_word_format = QtGui.QTextCharFormat()
        self.replacing_word_format.setForeground(QtGui.QColor(250, 250, 20))
        self.replacing_word_format.setBackground(QtGui.QColor(80, 170, 90))

        self.disabled_format = QtGui.QTextCharFormat()
        self.disabled_format.setFont(QtGui.QFont("Monospaced", 8))
        self.disabled_format.setForeground(QtGui.QColor(60, 60, 48))

        self.quotation_format = QtGui.QTextCharFormat()
        self.quotation_format.setForeground(QtGui.QColor(50, 200, 125))
        self.quotation_expression = re.compile(r"[\"'].*?[\"']")
        
        self.number_format = QtGui.QTextCharFormat()
        self.number_format.setForeground(QtGui.QColor(40, 125, 200))
        self.number_expression = re.compile(r"\d*\.?\d+")

        self.comment_format = QtGui.QTextCharFormat()
        self.comment_format.setFont(QtGui.QFont("Monospaced", 8))
        self.comment_format.setForeground(QtGui.QColor(125, 125, 125))
        self.comment_expression = re.compile(r"^(//|\\\\|#).*$", flags=re.MULTILINE)

        self.disable_native_highlight = False
        self.disable = False

        self.native_formatter = [(self.number_expression, self.number_format),
                               (self.quotation_expression, self.quotation_format),
                               (self.comment_expression, self.comment_format)]

    def highlightBlock(self, text):
        self.setFormat(0, len(text), self.default_format)
        if self.disable:
            return
        if not self.disable_native_highlight:
            for expression, format in self.native_formatter:
                for match in expression.finditer(text):
                    self.setFormat(match.start(), len(match.group(0)), format)
        user_data = self.currentBlockUserData()
        if user_data:
            for item in user_data.search_items:
                try:
                    self.highlight_replace_item(item)
                except AttributeError:
                    self.highlight_search_item(item)

    def highlight_replace_item(self, item):
        pos, length, replacing, original = item.position, item.length, \
                                 item.replacing_text, item.original_text

        text_format = self.original_word_format \
            if item.state in (ReplaceState.KEEP_OLD, ReplaceState.UNRESOLVED) else self.disabled_format
        self.setFormat(pos - self.currentBlock().position(), len(original), text_format)

        pos = pos + len(item.original_text)
        self.setFormat(pos - self.currentBlock().position(), len(replacing), self.disabled_format)

        text_format = self.replacing_word_format \
            if item.state in (ReplaceState.REPLACE, ReplaceState.UNRESOLVED) else self.disabled_format
        pos = pos + 1
        self.setFormat(pos - self.currentBlock().position(), len(replacing), text_format)

    def highlight_search_item(self, item):
        pos, length = item.position, item.length
        self.setFormat(pos - self.currentBlock().position(), length, self.original_word_format)


class FinderView(QtWidgets.QPlainTextEdit):

    class DynaLoad(object):
        STEP = 500000

        INITIALIZED, RUNNING, DEAMON, FINISHED = 0,1,2,3

        def __init__(self, view, text, i, ending_function=None):
            super(FinderView.DynaLoad, self).__init__()
            self.view = view
            self.text = text
            self.i = i
            self._cancelled = False
            self.status = self.INITIALIZED
            self.child = None
            self.ending_function = ending_function

        def cancel(self):
            self._cancelled = True
            if self.child:
                self.child.cancel()

        def __call__(self, *args, **kwargs):
            if not self._cancelled:
                self.status = self.RUNNING
                next_function = self.process()
                if next_function:
                    self.status = self.DEAMON
                    QtCore.QTimer.singleShot(20, next_function)

        def _end(self):
            self.status = self.FINISHED
            if self.ending_function:
                 self.ending_function()

        def current(self):
            if self.status not in (self.DEAMON, self.FINISHED):
                return self
            if self.child:
                return self.child.current()
            return None

        def process(self):
            if self.i * FinderView.DynaLoad.STEP < len(self.text):
                cursor = self.view.textCursor()
                cursor.movePosition(QtGui.QTextCursor.End)
                cursor.insertText(
                    self.text[self.i * FinderView.DynaLoad.STEP:(self.i + 1) * FinderView.DynaLoad.STEP])
                self.child = FinderView.DynaLoad(self.view, self.text, self.i + 1, self._end)
                return self.child
            self._end()
            return None


    def __init__(self, parent=None):
        super(FinderView, self).__init__(parent)

        self.dyna_load = None

        self.highlighter = FinderHighLighter(self.document())
        self.setReadOnly(True)
        self.setTextInteractionFlags(self.textInteractionFlags() | QtCore.Qt.TextSelectableByKeyboard)
        p = self.palette()
        p.setColor(QtGui.QPalette.Base, self.highlighter.default_format.background().color())
        p.setColor(QtGui.QPalette.Text, self.highlighter.default_format.foreground().color())
        self.setPalette(p)
        self.setFont(self.highlighter.default_format.font())

    def ensure_loaded(self):
        current = self.dyna_load and self.dyna_load.current()
        if current is not None:
            current.cancel()

            if self.document().isEmpty():
                self.setPlainText(self.current.text)
            else:
                next_function = current.process()
                while isinstance(next_function, self.DynaLoad):
                    next_function = next_function.process()
                if next_function:
                    next_function()

    def _load_ending(self):
        self.dyna_load = None

    def load_text(self, text):
        if self.dyna_load:
            self.dyna_load.cancel()
        try:
            self.setPlainText(text[0:FinderView.DynaLoad.STEP])
        except ValueError:
            self.setPlainText("Binary File")
        self.dyna_load = FinderView.DynaLoad(self, text, 1, self._load_ending)
        QtCore.QTimer.singleShot(30, self.dyna_load)
