import six
from kabaret.app import resources
from qtpy import QtWidgets, QtCore

from kabaret.app.ui.gui.widgets.editors.interface import Editor_Interface


class PathEditor(QtWidgets.QWidget, Editor_Interface):
    """
    Text field + file browser
    Editor Type Names:
        path
    Options:
        mode: 'r' Read, 'w' Write, 'd' Directory ('r' by default)
        filters: extension filters ('*' by default)
    """

    def __init__(self, parent, options):
        QtWidgets.QWidget.__init__(self, parent)
        Editor_Interface.__init__(self, parent)

        self._filter = '*'
        self._mode = 'r'
        self._multi = False

        self._path_line_edit = QtWidgets.QLineEdit()
        self._path_browse_btn = QtWidgets.QPushButton()
        self._path_browse_btn.setIcon(self.get_icon_by_ref(("icons.gui", "open_folder")))

        layout = QtWidgets.QHBoxLayout()
        self.setLayout(layout)
        layout.addWidget(self._path_line_edit, 9)
        layout.addWidget(self._path_browse_btn, 1)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(QtCore.Qt.AlignLeft)

        self._path_browse_btn.setMaximumWidth(64)

        self.setAcceptDrops(True)

        self._path_browse_btn.clicked.connect(self._browse_path)
        self._path_line_edit.returnPressed.connect(self.apply)
        self._path_line_edit.textEdited.connect(self.apply)

        self.apply_options(options)

    @classmethod
    def can_edit(cls, editor_type_name):
        return editor_type_name in ('path',)

    def _get_icon_for(self, text, resource_folder='icons.gui', icon_name=None):
        if icon_name is not None:
            return self._get_icon(icon_name, resource_folder)

        if text is None:
            return None
        first_word = text.split(' ', 1)[0]
        return self._get_icon(first_word.upper(), resource_folder)

    def get_icon_by_ref(self, icon_ref):
        try:
            resource_folder, icon_name = icon_ref
        except (TypeError, ValueError):
            icon = self._get_icon_for(
                None,
                icon_name=icon_ref
            )
        else:
            icon = self._get_icon_for(
                None,
                resource_folder=resource_folder,
                icon_name=icon_name,
            )
        return icon

    def _get_icon(self, icon_name, resource_folder='icons.flow'):
        if isinstance(icon_name, six.string_types):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get_icon(icon_ref, self.parentWidget())
        except resources.NotFoundError as err:
            self.session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
            return None
        return icon

    def _browse_path(self):
        dialog = QtWidgets.QFileDialog(self, "", self._path_line_edit.text())
        dialog.setOption(QtWidgets.QFileDialog.DontUseNativeDialog, True)

        if 'd' in self._mode:
            dialog.setFileMode(QtWidgets.QFileDialog.Directory)
            if '+' in self._mode or self._multi:
                dialog.setFileMode(QtWidgets.QFileDialog.DirectoryOnly)
                dialog.setOption(QtWidgets.QFileDialog.DontUseNativeDialog, True)
                file_view = dialog.findChild(QtWidgets.QListView, 'listView')

                # to make it possible to select multiple directories:
                if file_view:
                    file_view.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
                f_tree_view = dialog.findChild(QtWidgets.QTreeView)
                if f_tree_view:
                    f_tree_view.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
        else:
            if 'w' in self._mode:
                dialog.setAcceptMode(QtWidgets.QFileDialog.AcceptSave)
            else:
                dialog.setAcceptMode(QtWidgets.QFileDialog.AcceptOpen)
            if '+' in self._mode or self._multi:
                dialog.setFileMode(QtWidgets.QFileDialog.ExistingFiles)

        dialog.setNameFilter(self._filter.replace(';', ' '))

        dialog.exec_()
        if dialog.result() == QtWidgets.QFileDialog.Rejected:
            return
        path = ';'.join(dialog.selectedFiles())
        if path:
            self._path_line_edit.setText(path)
            self.apply()

    def apply_options(self, options):
        self._filter = options.get('filters', '*')
        self._mode = options.get('mode', 'r')
        self._multi = options.get('multi', self._multi)

    def set_editable(self, b):
        '''
        Must be implemented to prevent editing if b is False.
        Visual cue show also be given to the user.
        '''
        self._path_line_edit.setReadOnly(not b)
        self._path_browse_btn.setEnabled(b)

    def update_value(self):
        value = self.fetch_value()
        self._path_line_edit.setText(str(value))
        self._on_updated()

    def get_edited_value(self):
        try:
            return eval(self._path_line_edit.text().replace('\\', "\\\\"))
        except Exception:
            return self._path_line_edit.text()

    def _show_edited(self):
        self._path_line_edit.setProperty('edited', True)
        self.style().polish(self._path_line_edit)

    def _show_applied(self):
        '''
        Must be implemented to show that the displayed value
        as been saved.
        In a clean scenario, applying edits will trigger an update()
        and this state should disapear.
        If you are using the Editor without this kind of round trip,
        you can call update here.
        '''
        self._path_line_edit.setProperty('applying', True)

    def _show_clean(self):
        '''
        Must be implemented to show that the displayed value is
        up to date.
        '''
        self._path_line_edit.setProperty('edited', False)
        self._path_line_edit.setProperty('applying', False)
        self.style().polish(self._path_line_edit)

    def _show_error(self, error_message):
        '''
        Must be implemented to show that the given error occured.
        '''
        self._path_line_edit.setProperty('error', True)
        self.style().polish(self._path_line_edit)
        self._path_line_edit.setToolTip('!!!\nERROR: %s' % (error_message,))

    def dragEnterEvent(self, event):
        data = event.mimeData()
        urls = data.urls()
        if len(urls) == 1 and urls[0].scheme() == 'file':
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        data = event.mimeData()
        urls = data.urls()
        if len(urls) == 1 and urls[0].scheme() == 'file':
            event.acceptProposedAction()

    def dropEvent(self, event):
        data = event.mimeData()
        urls = data.urls()
        if len(urls) == 1 and urls[0].scheme() == 'file':
            filepath = str(urls[0].toLocalFile())#[1:]
            self._path_line_edit.setText(filepath)
            self._on_edited()
