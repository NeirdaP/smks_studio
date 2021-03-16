import re
import logging
import functools
from qtpy import QtCore, QtWidgets, QtGui
import smks_studio.flow.common.dcc_scripts.maya.unit_test.sanitychecker as sanitychecker

logger = logging.getLogger(__name__)
sanitychecker.logger = logger


STYLESHEET = '''
QWidget#Status[status="success"] {background-color: rgba(0,255,0,0.2)}
QCheckBox[status="success"] {color: rgba(0,255,190,190.8)}
QWidget#Status[status="failure"] {background-color: rgba(255,0,0,0.2)}
QCheckBox[status="failure"] {color: rgba(255,190,190,0.8)}
'''


class HtmlStreamHandler(logging.StreamHandler):
    CRITICAL = {'color': 'brown', 'size': '120%', 'special': 'font-weight:bold', 'after': '' }
    ERROR    = {'color': '#faa', 'size': '100%', 'special': '', 'after': ''}
    WARNING  = {'color': 'darkorange', 'size': '100%', 'special': '', 'after': ''}
    INFO     = {'size': '100%', 'special': '', 'after': ''}
    DEFAULT  = {'size': '100%', 'special': '', 'after': ''}
    DEBUG    = {'color': 'grey', 'size': '100%', 'special': '', 'after': ''}
    SUCCESS  = {'color': '#afa', 'size': '100%', 'special': '', 'after': ''}

    def __init__(self, stream=None):
        super(HtmlStreamHandler, self).__init__(stream=stream)

    @classmethod
    def _get_params(cls, level):
        if level == 33:               return cls.SUCCESS  # logger.log(33, 'Message')
        elif level >= logging.CRITICAL:return cls.CRITICAL
        elif level >= logging.ERROR:   return cls.ERROR
        elif level >= logging.WARNING: return cls.WARNING
        elif level >= logging.INFO:    return cls.INFO
        elif level >= logging.DEBUG:   return cls.DEBUG
        else:                          return cls.DEFAULT

    def format(self, record):
        text = super(HtmlStreamHandler, self).format(record)
        # text = logging.StreamHandler.format(self, record)  # TODO: Changer logging.StreamHandler?
        params = self._get_params(record.levelno)
        style = 'style="font-size:{size};{special}"'.format(**params)
        if params.get('color'):
            style = style.replace('style="', 'style="color:{color};').format(**params)
        result = '<span class="{0}" {1}>{2}</span>{after}'.format(record.levelname.lower(), style, text, **params)
        return result



class QLoggerHandler(HtmlStreamHandler):
    def __init__(self, signal):
        super(QLoggerHandler, self).__init__()
        self.signal = signal

    def emit(self, record):
        message = self.format(record)
        self.signal.emit(QtCore.SIGNAL("logMsg(QString)"), message)


class LogPanel(QtWidgets.QDockWidget):
    changed_loglevel = QtCore.Signal(str)

    def __init__(self, parent=None):
        super(LogPanel, self).__init__(parent=parent)
        self.setWindowTitle('Logs')
        self.setObjectName('docklogs')
        self.levels = ['Debug', 'Info', 'Warning', 'Error']
        self.interface = {}
        self.setFeatures(QtWidgets.QDockWidget.DockWidgetFloatable | QtWidgets.QDockWidget.DockWidgetMovable)
        self.interface['main'] = QtWidgets.QWidget()
        self.interface['layoutv'] = QtWidgets.QVBoxLayout()
        self.interface['layouth'] = QtWidgets.QHBoxLayout()
        self.interface['label'] = QtWidgets.QLabel('Logs Level:')
        self.interface['levels'] = QtWidgets.QComboBox()
        self.interface['levels'].insertItems(0, self.levels)
        self.interface['levels'].currentIndexChanged.connect(self.set_loglevel)
        self.interface['textedit'] = QtWidgets.QTextBrowser()
        # self.interface['textedit'].setStyleSheet('font-size: 20px')
        self.interface['textedit'].setOpenExternalLinks(True)
        self.interface['textedit'].setOpenLinks(True)
        self.interface['clear'] = QtWidgets.QPushButton('Clear')
        self.interface['clear'].clicked.connect(self.interface['textedit'].clear)
        self.interface['layouth'].addStretch()
        self.interface['layouth'].addWidget(self.interface['label'])
        self.interface['layouth'].addWidget(self.interface['levels'])
        self.interface['layouth'].addStretch()
        self.interface['layouth'].addWidget(self.interface['clear'])
        self.interface['layoutv'].addLayout(self.interface['layouth'])
        self.interface['layoutv'].addWidget(self.interface['textedit'])
        self.interface['main'].setLayout(self.interface['layoutv'])
        self.setWidget(self.interface['main'])
        # Use old syntax signals as you can't have multiple inheritance with QObject
        self.emitter = QtCore.QObject()
        self.connect(self.emitter, QtCore.SIGNAL("logMsg(QString)"), self.interface['textedit'].append)
        self.handler = QLoggerHandler(self.emitter)
        formatter = logging.Formatter('<span title="line %(lineno)d">%(levelname)s: %(message)s</span>')
        self.handler.setFormatter(formatter)
        root = logging.getLogger(__name__)
        root.propagate = True
        root.addHandler(self.handler)

    def set_loglevel(self, level=''):
        block_signals(self.interface.values(), True)
        if level not in self.levels:
            level = self.interface['levels'].currentText()
        logger.setLevel(level.upper())
        name = logging.getLevelName(logger.level)
        self.interface['levels'].setCurrentIndex(self.interface['levels'].findText(name.capitalize()))
        block_signals(self.interface.values(), False)
        self.changed_loglevel.emit(level)


class SanityCheckerUI(object):
    """Provide an automatic UI for the sanitychecker"""
    def __init__(self, checker, mainwindow):
        super(SanityCheckerUI, self).__init__()
        self.btnfix = True
        self.btncheck = True
        self.btnselect = True
        self.checker = checker
        self.mainwindow = mainwindow
        self.interface = {i: {} for i in ['category', 'checks', 'finalbuttons']}
        self.log_panel = LogPanel()
        self.create_ui()
        self.interface['category']['combobox'].currentIndexChanged.connect(self.change_category)
        self.interface['finalbuttons']['startchecks'].clicked.connect(self.start_allchecks)
        self.window.addDockWidget(QtCore.Qt.RightDockWidgetArea, self.log_panel)
        self.centralwidget.setSizePolicy(QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed))
        self.window.closeEvent = self.closeEvent
        self.window.show()

    def create_ui(self):
        """Create the basic interface"""
        self.window = QtWidgets.QMainWindow(self.mainwindow)
        self.window.setWindowTitle('Sanity Checks')
        self.window.setStyleSheet(STYLESHEET)
        self.centralwidget = QtWidgets.QWidget(self.window)
        self.window.setCentralWidget(self.centralwidget)
        self.layoutv = QtWidgets.QVBoxLayout(self.centralwidget)

        self.interface['category']['layouth'] = QtWidgets.QHBoxLayout()
        self.interface['category']['label'] = QtWidgets.QLabel('Department:')
        self.interface['category']['combobox'] = QtWidgets.QComboBox()
        self.interface['category']['combobox'].setView(QtWidgets.QListView())
        self.interface['category']['combobox'].setStyleSheet("QListView::item {height:20px;}")
        self.interface['category']['combobox'].setFixedHeight(20)
        categories = [check.categories for check in self.checker.checklist]
        categories = sorted(list(set([item for sublist in categories for item in sublist])))
        self.interface['category']['combobox'].insertItems(0, categories)
        self.interface['category']['layouth'].addWidget(self.interface['category']['label'])
        self.interface['category']['layouth'].addWidget(self.interface['category']['combobox'])
        self.layoutv.addLayout(self.interface['category']['layouth'])

        self.interface['checkslayout'] = QtWidgets.QVBoxLayout()
        self.interface['checkslayout'].setMargin(0)
        self.interface['checkslayout'].setSpacing(0)
        for check in self.checker.checklist:
            self.interface['checks'][check] = {}
            self.interface['checks'][check]['wcontainer'] = QtWidgets.QWidget()
            self.interface['checks'][check]['wcontainer'].setContentsMargins(0, 0, 0, 0)
            self.interface['checks'][check]['wcontainer'].setObjectName('Status')
            self.interface['checks'][check]['layouth'] = QtWidgets.QHBoxLayout()
            self.interface['checks'][check]['layouth'].setSpacing(4)
            self.interface['checks'][check]['checkbox'] = QtWidgets.QCheckBox(check.name)
            self.interface['checks'][check]['checkbox'].setCheckState(QtCore.Qt.CheckState.Checked)
            self.interface['checks'][check]['checkbox'].setToolTip(check.description)
            self.interface['checks'][check]['btncheck'] = QtWidgets.QPushButton('Check')
            self.interface['checks'][check]['btnselect'] = QtWidgets.QPushButton('Select Nodes')
            self.interface['checks'][check]['btnfix'] = QtWidgets.QPushButton('Fix')
            self.interface['checks'][check]['btnselect'].setEnabled(False)
            self.interface['checks'][check]['btncheck'].clicked.connect(functools.partial(self.start_check, check))
            self.interface['checks'][check]['btnselect'].clicked.connect(check.select_nodes)
            self.interface['checks'][check]['btnfix'].clicked.connect(check.fixer)
            self.interface['checks'][check]['layouth'].addWidget(self.interface['checks'][check]['checkbox'])
            self.interface['checks'][check]['layouth'].addStretch()
            self.interface['checks'][check]['layouth'].addWidget(self.interface['checks'][check]['btncheck'])
            self.interface['checks'][check]['layouth'].addWidget(self.interface['checks'][check]['btnselect'])
            self.interface['checks'][check]['layouth'].addWidget(self.interface['checks'][check]['btnfix'])
            self.interface['checks'][check]['wcontainer'].setLayout(self.interface['checks'][check]['layouth'])
            self.interface['checkslayout'].addWidget(self.interface['checks'][check]['wcontainer'])
        self.layoutv.addLayout(self.interface['checkslayout'])
        self.layoutv.addStretch()

        self.interface['finalbuttons']['layouth'] = QtWidgets.QHBoxLayout()
        self.interface['finalbuttons']['layouth'].setSpacing(2)
        self.interface['finalbuttons']['startchecks'] = QtWidgets.QPushButton('Start Checks')
        self.interface['finalbuttons']['startchecks'].setFixedHeight(30)
        self.interface['finalbuttons']['layouth'].addWidget(self.interface['finalbuttons']['startchecks'])
        self.layoutv.addLayout(self.interface['finalbuttons']['layouth'])
        self.layoutv.addWidget(self.log_panel)
        self.change_category()
        self.set_buttonsvisibility()
        self.read_qsettings()

    def set_buttonsvisibility(self):
        """Hide or show check buttons (Check/Select/Fix) based on the class attributes"""
        btns = {'btnfix': self.btnfix, 'btncheck': self.btncheck, 'btnselect': self.btnselect}
        for check in self.interface['checks']:
            for btn in btns:
                if not btns[btn]:
                    self.interface['checks'][check][btn].sizePolicy().setRetainSizeWhenHidden(False)
                    self.interface['checks'][check][btn].hide()
                elif not getattr(check, btn.replace('btn', '')):
                    self.interface['checks'][check][btn].sizePolicy().setRetainSizeWhenHidden(True)
                    self.interface['checks'][check][btn].hide()

    def refresh_ui(self, check, status):
        """Automatically set the according colors in the UI depending of the returned states"""
        updateStyle(self.interface['checks'][check]['checkbox'], 'status', status)
        updateStyle(self.interface['checks'][check]['wcontainer'], 'status', status)
        QtGui.qApp.processEvents()
        if status == 'failure' and check.nodes:
            self.interface['checks'][check]['btnselect'].setEnabled(True)
        else:
            self.interface['checks'][check]['btnselect'].setEnabled(False)

    def get_category(self):
        return self.interface['category']['combobox'].currentText()

    def set_category(self, category):
        index = self.interface['category']['combobox'].findText(category)
        self.interface['category']['combobox'].setCurrentIndex(index)

    def change_category(self):
        """ Change the checks visible depending on the category selected"""
        category = self.get_category()
        for check in self.interface['checks']:
            self.interface['checks'][check]['wcontainer'].hide()  # Hide everyone of them to avoid the UI to "jump"
            self.refresh_ui(check, '')
        for check in self.interface['checks']:
            if category in check.categories:
                self.interface['checks'][check]['wcontainer'].show()

    def start_check(self, check):
        self.refresh_ui(check, '')
        result = check.start_check()
        if result[0]:
            self.refresh_ui(check, 'success')
        else:
            self.refresh_ui(check, 'failure')
        self.log_panel.interface['textedit'].append('-----------------------------------')


    def start_allchecks(self):
        category = self.get_category()
        for check in self.checker.checklist:
            self.refresh_ui(check, '')
        for check in self.checker.checklist:
            if category in check.categories and self.interface['checks'][check]['checkbox'].isChecked():
                self.start_check(check)

    def closeEvent(self, event):
        """Force the log panel to close when we close the main window and save Qt settings"""
        self.log_panel.close()
        self.settings.setValue("geometry", self.window.saveGeometry())
        self.settings.setValue("windowState", self.window.saveState())
        self.settings.setValue("logslevel", self.log_panel.interface['levels'].currentText())
        super(QtWidgets.QMainWindow, self.window).closeEvent(event)

    def read_qsettings(self):
        self.settings = QtCore.QSettings('supamonks', 'SanityChecker')
        if self.settings.value('initialised_once'):
            self.window.restoreGeometry(self.settings.value('geometry'))
            self.window.restoreState(self.settings.value('windowState'))
            self.log_panel.set_loglevel(self.settings.value('logslevel'))
        else:
            self.log_panel.set_loglevel('Warning')
            self.settings.setValue('initialised_once', 1)


def updateStyle(obj, name, value):
    """Update the specific object for UI modifications"""
    obj.setProperty(name, value)
    obj.setStyle(obj.style())

def block_signals(iterable, block):
    """Block all Qt signals at once when modifying the UI"""
    for i in iterable:
        i.blockSignals(block)
