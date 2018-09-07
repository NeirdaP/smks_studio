import re

from qtpy import QtWidgets, QtGui, QtCore


class FinderHighLighter(QtGui.QSyntaxHighlighter):

    def __init__(self, text_document=None):
        super(FinderHighLighter, self).__init__(text_document)

        self.highlight_format = QtGui.QTextCharFormat()
        self.highlight_format.setFont(QtGui.QFont("Calibri", 12, QtGui.QFont.Bold))
        self.highlight_format.setForeground(QtGui.QColor(200, 180, 20))
        self.highlight_format.setBackground(QtGui.QColor(70, 83, 70))

        self.default_format = QtGui.QTextCharFormat()
        self.default_format.setFont(QtGui.QFont("Calibri", 12))
        self.default_format.setForeground(QtGui.QColor(200, 200, 200))
        self.default_format.setBackground(QtGui.QColor(30, 30, 24))

        self.quotation_format = QtGui.QTextCharFormat()
        self.quotation_format.setForeground(QtGui.QColor(50, 200, 125))
        self.quotation_expression = re.compile(r"[\"'].*?[\"']")
        
        self.number_format = QtGui.QTextCharFormat()
        self.number_format.setForeground(QtGui.QColor(40, 125, 200))
        self.number_expression = re.compile(r"\d*\.?\d+")

        self.comment_format = QtGui.QTextCharFormat()
        self.comment_format.setForeground(QtGui.QColor(125, 125, 125))
        self.comment_expression = re.compile(r"^\\\\.*\n")

        self.formatted = []

        self.native_formatter = [(self.number_expression, self.number_format),
                               (self.quotation_expression, self.quotation_format),
                               (self.comment_expression, self.comment_format)]
        self.formatter_list = []
        text_document.contentsChanged.connect(self._reset_formatted)

    def _reset_formatted(self):
        # self.formatted = []
        pass

    def highlightBlock(self, text):
        # self.setFormat(0, len(text), self.default_format)
        for expression, format in self.native_formatter:
            for match in expression.finditer(text):
                self.setFormat(match.start(), len(match.group(0)), format)

        for expression, format in self.formatter_list:
            for match in expression.finditer(text):
                self.formatted.append((match.start(), len(match.group(0))))
                self.setFormat(match.start(), len(match.group(0)), format)

    def add_formatter(self, expression, format):
        if isinstance(expression, basestring):
            expression = r"%s" % expression
        self.formatter_list.append((expression, format))

    def add_highlight(self, expression):
        if isinstance(expression, basestring):
            expression = r"%s" % expression
        self.add_formatter(re.compile(expression), self.highlight_format)

    def reset_formatter(self):
        self.formatter_list = []


class ReplacerHighlighter(FinderHighLighter):

    def __init__(self, document_text, original_finder):
        super(ReplacerHighlighter, self).__init__(document_text)
        self.original_finder = original_finder

    def highlightBlock(self, text):
        if not self.original_finder.highlighter.formatted:
            self.original_finder.highlighter.rehighlight()

        # for expression, format in self.native_formatter:
        #     for match in expression.finditer(text):
        #         self.setFormat(match.start(), len(match.group(0)), format)

        for pos, length in self.original_finder.highlighter.formatted:
            for expression, format in self.formatter_list:
                match = expression.match(text, pos)
                if match and match.start() == pos:
                    self.formatted.append((match.start(), len(match.group(0))))
                    self.setFormat(match.start(), len(match.group(0)), format)


class FinderView(QtWidgets.QTextBrowser):

    def __init__(self, parent=None):
        super(FinderView, self).__init__(parent)
        self.highlighter = FinderHighLighter(self.document())
        self.setReadOnly(True)
        p = self.palette()
        p.setColor(QtGui.QPalette.Base, self.highlighter.default_format.background().color())
        p.setColor(QtGui.QPalette.Text, self.highlighter.default_format.foreground().color())
        self.setPalette(p)
        self.setFont(self.highlighter.default_format.font())

    def add_formatter(self, expression, format):
        self.highlighter.add_formatter(expression, format)

    def add_highlight(self, expression):
        self.highlighter.add_highlight(expression)

    def set_highlight_back(self, color):
        self.highlighter.highlight_format.setBackground(color)


class ReplacerView(QtWidgets.QTextBrowser):

    def __init__(self, original_finder, parent=None):
        super(ReplacerView, self).__init__(parent)
        self.highlighter = ReplacerHighlighter(self.document(), original_finder)
        self.original_finder = original_finder
        self.setReadOnly(True)
        p = self.palette()
        p.setColor(QtGui.QPalette.Base, self.highlighter.default_format.background().color())
        p.setColor(QtGui.QPalette.Text, self.highlighter.default_format.foreground().color())
        self.setPalette(p)
        self.setFont(self.highlighter.default_format.font())
        self.textChanged.connect(self.do_replace)
        self.replacement = dict()

    def add_formatter(self, expression, format):
        self.highlighter.add_formatter(expression, format)

    def add_replacement(self, expression, replace):
        if isinstance(expression, basestring):
            expression = r"%s" % expression
        self.replacement[expression] = replace
        self.highlighter.add_highlight(replace)

    def set_highlight_back(self, color):
        self.highlighter.highlight_format.setBackground(color)

    def do_replace(self):
        self.blockSignals(True)
        text = self.toPlainText()
        for expression, replace in self.replacement.iteritems():
            text = re.sub(expression, replace, text)
        self.setPlainText(text)
        self.blockSignals(False)
