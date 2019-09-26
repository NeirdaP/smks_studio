import os
import fnmatch

from ..qt import QtCore, QtWidgets

from six import string_types as basestring

from . import log_widget


def get_string(v):
    # This is to deal with PyQt/PySide strings
    try:
        return v.toString()
    except AttributeError:
        return str(v)


class ListWidget(QtWidgets.QWidget):
    # NB: PLEASE SYNC THIS CODE WITH /SupaDevRepository/python/smks/appli/modules/rvs/dialogs.py -> _ComplexMultiSelect class
    def __init__(self, parent, single_selection=True):
        super(ListWidget, self).__init__(parent)

        # config        
        self._filter_case_sensitive = False
        self._filters = []
        self._single_selection = False
                
        # left widgets
        self.filter_le = QtWidgets.QLineEdit(self)
        self.filter_le.setToolTip('Filter list\nSeparate filters with a space, they are or\'ed filters together.\nYou can use straight strings or wildcard patterns.')
        self.filter_case_cb = QtWidgets.QCheckBox(self)
        self.filter_case_cb.setToolTip('Use case sensitive filter')
        self.select_all_btn = QtWidgets.QToolButton(self)
        self.select_all_btn.setText('*')
        self.select_all_btn.setToolTip('Select all')
        
        self.lw = QtWidgets.QListWidget(self)
        self.lw.setSelectionRectVisible(True)
        self.lw.setSelectionMode(self.lw.ExtendedSelection)
    
        # left to right controls
        self._add_to_selected = QtWidgets.QToolButton(self)
        self._add_to_selected.setText('>>')
        self._add_to_selected.setToolTip('Add to selected items')
        self._add_to_selected.clicked.connect(self._on_add_to_selected)
        
        self._remove_from_selected = QtWidgets.QToolButton(self)
        self._remove_from_selected.setText('<<')
        self._remove_from_selected.setToolTip('Remove from selected items')
        self._remove_from_selected.clicked.connect(self._on_remove_from_selected)
        
        # right widgets
        self.selected_panel = QtWidgets.QWidget(self)
        self.selected_panel.setLayout(QtWidgets.QVBoxLayout())
        self.selected_panel.layout().setContentsMargins(0,0,0,0) 
        self.selected_lw = QtWidgets.QListWidget(self.selected_panel)
        self.selected_lw.setSelectionRectVisible(True)
        self.selected_lw.setSelectionMode(self.selected_lw.ExtendedSelection)
        self.selected_panel.layout().addWidget(self.selected_lw)
        
        # Layouts
        filter_lo = QtWidgets.QHBoxLayout()
        filter_lo.addWidget(self.filter_le)
        filter_lo.addWidget(self.filter_case_cb)
        filter_lo.addWidget(self.select_all_btn)
        
        left_layout = QtWidgets.QVBoxLayout()
        left_layout.setContentsMargins(0,0,0,0) 
        left_layout.addLayout(filter_lo)
        left_layout.addWidget(self.lw)
        
        left_to_right_lo = QtWidgets.QVBoxLayout()
        left_to_right_lo.setContentsMargins(0,0,0,0) 
        left_to_right_lo.addWidget(self._add_to_selected)
        left_to_right_lo.addWidget(self._remove_from_selected)
        
        right_layout = QtWidgets.QHBoxLayout()
        right_layout.setContentsMargins(0,0,0,0) 
        right_layout.addWidget(self.selected_panel)

        self.setLayout(QtWidgets.QHBoxLayout())
        self.layout().setContentsMargins(0,0,0,0) 
        self.layout().addLayout(left_layout)
        self.layout().addLayout(left_to_right_lo)
        self.layout().addLayout(right_layout)
        
        self.setSizePolicy(
            QtWidgets.QSizePolicy(
                QtWidgets.QSizePolicy.Expanding,
                QtWidgets.QSizePolicy.Expanding,
            )
        )
        
        self.select_all_btn.clicked.connect(self._select_all_btn_clicked)
        self.filter_case_cb.stateChanged.connect(self._filter_case_cb_state_changed)
        self.filter_le.textChanged.connect(self.set_filter)
    
        if single_selection:
            self.set_single_selection()
            
    def set_single_selection(self):
        self._single_selection = True
        self.lw.setSelectionMode(self.lw.SingleSelection)
        self.select_all_btn.hide()
        self.selected_panel.hide()
        self._add_to_selected.hide()
        self._remove_from_selected.hide()
        
    def _on_add_to_selected(self):
        selected = self.get_selected()
        new_selected = set(selected+[ str(item.text()) for item in self.lw.selectedItems() ])
        self.selected_lw.clear()
        self.selected_lw.addItems(sorted(new_selected))
        self._update_hidden()
        
    def _on_remove_from_selected(self):
        selected = self.get_selected()
        to_remove = [ str(item.text()) for item in self.selected_lw.selectedItems() ]
        self.selected_lw.clear()
        new_selected = [ i for i in selected if i not in to_remove ]
        self.selected_lw.addItems(new_selected)
        self._update_hidden()
        
    def _select_all_btn_clicked(self, _=None):
        self.lw.selectAll()
        
    def _filter_case_cb_state_changed(self, state):
        self._filter_case_sensitive = state != QtCore.Qt.Unchecked
        self._update_hidden()
        
    def set_filter(self, filter):
        # FUCK PyQt:
        filter = str(filter)
        
        self.lw.clearSelection()
        self._filters = []
        if filter:
            for i in filter.split(' '):
                i = i.strip()
                if not i:
                    continue
                if '*' not in i and '?' not in i:
                    i = '*%s*'%(i,)
                self._filters.append(i)
        self._update_hidden()
        
    def set_value(self, value):
        self.set_filter('')
        self.filter_le.setText('')

        self.lw.clear()
        self.selected_lw.clear()
        self.lw.addItems(sorted(value))
        
        self._update_hidden()
    
    def _update_hidden(self):
        match = fnmatch.fnmatch
        if self._filter_case_sensitive:
            match = fnmatch.fnmatchcase
        filters = self._filters # for speed... LOL!
        
        selected = []
        if not self._single_selection:
            # in multi selection, the item in the selected listwidget are hidden:
            selected = self.get_selected()
            
        for i in xrange(self.lw.count()):
            item = self.lw.item(i)
            if not filters and not selected:
                item.setHidden(False)
                continue
            
            item_label = str(item.text())
            hidden = True
            if item_label not in selected:
                if filters:
                    for f in filters:
                        if match(item_label, f):
                            hidden = False
                            break
                else:
                    hidden = False
            item.setHidden(hidden)
    
    def get_selected(self):
        ret = [ str(self.selected_lw.item(row).text()) for row in xrange(self.selected_lw.count()) ]
        return ret

    def get_value(self):
        ret = self.get_selected()
        if not ret:
            ret = [ str(item.text()) for item in self.lw.selectedItems() ]

        if self._single_selection:
            ret = ret and ret[0] or None
        return ret

class FileSelectorWidget(QtWidgets.QWidget):
    
    def __init__(self, parent, app, value, open_mode=True):
        super(FileSelectorWidget, self).__init__(parent)
        self._open_mode = open_mode
        
        self.app = app
        
        vlo = QtWidgets.QVBoxLayout()
        #vlo.setContentsMargins(0,0,0,0)
        #vlo.setSpacing(0)
        
        hlo = QtWidgets.QHBoxLayout()
        hlo.setContentsMargins(0,0,0,0)
        hlo.setSpacing(0)

        tb = QtWidgets.QToolButton(self)
        tb.setText('?')
        tb.clicked.connect(self._on_show_infos)
        hlo.addWidget(tb)

        self._le = QtWidgets.QLineEdit(self)
        self._le.textChanged.connect(self._on_value_changed)
        
        if not isinstance(value, basestring):
            if value is None:
                value = ''
            else:
                value = repr(value)
        hlo.addWidget(self._le)

        ptb = QtWidgets.QToolButton(self)
        ptb.setText('<')
        m = QtWidgets.QMenu(ptb)
        for protocol_name, presets in app.session().get_protocol_presets().items():
            if not presets:
                continue
            sm = m.addMenu(protocol_name)
            for preset in presets:
                sm.addAction(preset, lambda p=preset: self.apply_preset(p))
        ptb.setMenu(m)
        ptb.setPopupMode(ptb.InstantPopup)
        hlo.addWidget(ptb)

        tb = QtWidgets.QToolButton(self)
        tb.setText('...')
        tb.clicked.connect(self._on_browse)
        hlo.addWidget(tb)

        vlo.addLayout(hlo)
        
        self._info_lb = QtWidgets.QLabel(self)
        vlo.addWidget(self._info_lb)
        
        self.setLayout(vlo)

        self._default_browse_path = None
        self._expanded_open_value = None
        self._expanded_save_value = None

        self.set_value(value)

    def get_value(self):
        return get_string(str(self._le.text()).strip())
    
    def set_value(self, value):
        self._le.setText(value)
        self._on_value_changed(value)

    def apply_preset(self, preset):
        self.set_value(preset)
        
    def _on_value_changed(self, value):
        #self._info_lb.setText('Click "?" to get informations on this path...')
        self._info_lb.setText('')
        self._info_lb.hide()
        self._on_show_infos()

    def _on_show_infos(self):        
        value = self.get_value()
        
        self._info_lb.show()
        self._info_lb.setText('')
        self._default_browse_path = value
        browse_infos = ''
        self._expanded_open_value = '???'
        open_infos = ''
        self._expanded_save_value = '???'
        save_infos = ''
        if value:
            # OPEN
            try:
                protocol_file = self.app.session().get_read_protocol(value)
            except ValueError as err:
                if self._open_mode:
                    self._default_browse_path = None
                open_infos = 'Open Error :'+str(err)
            else:
                try:
                    local_path = protocol_file.get_read_local_filename()
                except:
                    if self._open_mode:
                        self._default_browse_path = None
                    open_infos = 'Path not readable'
                else:
                    if self._open_mode:
                        self._default_browse_path = local_path
                    self._expanded_open_value = local_path
                    open_infos = 'Open: '+self._expanded_open_value
            
            # SAVE
            try:
                protocol_file = self.app.session().get_write_protocol(value)
            except ValueError as err:
                if not self._open_mode:
                    self._default_browse_path = None
                save_infos = 'Save Error: '+str(err)
            else:
                try:
                    local_path = protocol_file.get_write_local_filename()
                except:
                    if not self._open_mode:
                        self._default_browse_path = None
                    save_infos = 'Path not writable'
                else:
                    if not self._open_mode:
                        self._default_browse_path = local_path
                    self._expanded_save_value = local_path
                    save_infos = 'Save: '+self._expanded_save_value

        # Try from the main stage OPOEN path (we never use the SAVE path of the main stage.)
        if not self._default_browse_path:
            stage = self.app.session().stage()
            if stage:
                default_path = stage.filename()
                if default_path:
                    try:
                        protocol_file = self.app.session().get_read_protocol(default_path)
                    except ValueError as err:
                        self._default_browse_path = None
                        browse_infos = 'Browse Error: '+str(err)
                    else:
                        try:
                            self._default_browse_path = protocol_file.get_read_local_filename()
                        except:
                            browse_infos = 'Even main stage path is not browsable :/'
                            self._default_browse_path = None
                        else:
                            browse_infos = 'Browse: '+self._default_browse_path
        else:
            browse_infos = 'Browse: '+self._default_browse_path
            
        self._info_lb.setText(
            '\n'.join((open_infos, save_infos, browse_infos))
        )
        
        if self._open_mode:
            p = self._expanded_open_value
        else:
            p = self._expanded_save_value
        if os.path.exists(p):
            self._le.setStyleSheet('')
        else:
            self._le.setStyleSheet('QWidget { background-color: #FF8888; }')
    
    def _on_browse(self, toggled=None):
        if self._open_mode:
            return self._on_browse_open()
        else:
            return self._on_browse_save()
        
    def _on_browse_open(self):
        returned = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select File To Open', self._default_browse_path,
        )
        if isinstance(returned, tuple):
            # pyside vs pyqt :/
            path, filter = returned
        else:
            path = returned
        if path:
            self.set_value(path)

    def _on_browse_save(self):
        returned = QtWidgets.QFileDialog.getSaveFileName(
            self, 'Select File To Save', self._default_browse_path,
        )
        if isinstance(returned, tuple):
            # pyside vs pyqt :/
            path, filter = returned
        else:
            path = returned
        if isinstance(returned, tuple):
            # pyside vs pyqt :/
            path, filter = returned
        else:
            path = returned
        if path:
            self.set_value(path)


class InputDialog(QtWidgets.QDialog):
    
    def __init__(self, app, parent, input_request):
        super(InputDialog, self).__init__(parent)
        self.input_request = input_request
        
        self.setWindowTitle(input_request.title)
        
        self._w_to_field = {}
        
        self.setLayout(QtWidgets.QGridLayout())
        
        for field_name, field_type, options in input_request.entries:
            if field_type == 'hidden':
                continue
            
            elif field_type == 'text':
                w = QtWidgets.QLabel(self)
                w.setText(field_name)
                w.get_value = lambda w=w: get_string(w.text())
                self._add_to_layout(w)
            
            elif field_type == 'pick_item':
                from . import picker 
                w = picker.ItemPicker(app, self)
                w.get_value = w.get_selected_item_path
                self._add_to_layout(w, field_name)
            
            elif field_type == 'select_one' or field_type[0] == 'select_one':
                w = ListWidget(self)
                w.setEnabled(options.get('enabled', True))
                w.set_single_selection()
                w.set_value(input_request.values.get(field_name))
                if field_type[0] == 'select_one':
                    value_to_set = field_type[1]
                    w.lw.itemDoubleClicked.connect(lambda item, value=value_to_set: self._on_button(value))
                self._add_to_layout(w, field_name)
                            
            elif field_type == 'select_list':
                w = ListWidget(self, single_selection=False)
                w.setEnabled(options.get('enabled', True))
                w.set_value(input_request.values.get(field_name))
                self._add_to_layout(w, field_name)
                            
            elif field_type == 'label':
                w = QtWidgets.QLabel(self)
                value = input_request.values.get(field_name)
                if not isinstance(value, basestring):
                    if value is None:
                        value = ''
                    else:
                        value = repr(value)
                w.setText(value)
                w.get_value = lambda v=value: v
                self._add_to_layout(w, field_name)
            
            elif field_type == 'bool':
                w = QtWidgets.QCheckBox(self)
                value = input_request.values.get(field_name) and True or False
                w.setChecked(value)
                w.get_value = lambda w=w: w.isChecked()
                self._add_to_layout(w, field_name)
                
            elif field_type == 'multiline':
                w = QtWidgets.QTextEdit(self)
                w.setReadOnly(options.get('enabled', True) and options.get('read_only', True))
                w.setAcceptRichText(options.get('html', False))
                value = input_request.values.get(field_name)
                if not isinstance(value, basestring):
                    if value is None:
                        value = ''
                    else:
                        value = repr(value)
                if options.get('html', False):
                    w.setHtml(value)
                else:
                    w.setPlainText(value)
                w.get_value = lambda w=w: w.toPlainText()
                self._add_to_layout(w, field_name)

            elif field_type == 'html':
                w = log_widget.LogWidget(self)
                w.setMinimumSize(QtCore.QSize(400, 400))
                value = input_request.values.get(field_name)
                if not isinstance(value, basestring):
                    if value is None:
                        value = ''
                    else:
                        value = repr(value)
                w.set_html(value)
                w.get_value = lambda w=w, v=value: value
                self._add_to_layout(w, field_name)
                w.resize(w.sizeHint())

            elif field_type == 'browse_open':
                w = FileSelectorWidget(self, app, input_request.values.get(field_name))
                self._add_to_layout(w, field_name)

            elif field_type == 'browse_save':
                w = FileSelectorWidget(self, app, input_request.values.get(field_name), False)
                self._add_to_layout(w, field_name)

            else:
                w = QtWidgets.QLineEdit(self)
                value = input_request.values.get(field_name)
                if not isinstance(value, basestring):
                    if value is None:
                        value = ''
                    else:
                        value = repr(value)
                w.setText(value)
                w.get_value = lambda w=w: get_string(w.text())
                self._add_to_layout(w, field_name)

            self._w_to_field[w] = field_name
            
        buttons_lo = QtWidgets.QHBoxLayout()
        for label, value in input_request.buttons:
            b = QtWidgets.QPushButton(self)
            b.setText(label)
            b.clicked.connect(lambda checked=None, v=value: self._on_button(v))
            buttons_lo.addWidget(b)
        self._add_layout_to_layout(buttons_lo)
    
    def _add_to_layout(self, widget, label=None):
        lo = self.layout()
        y = lo.rowCount()
        if label and not label.startswith('_'):
            label = QtWidgets.QLabel(label)
            label.setBuddy(widget)
            self.layout().addWidget(label, y, 0)
            self.layout().addWidget(widget, y, 1)
        else:
            self.layout().addWidget(widget, y, 0, 1, 2)
    
    def _add_layout_to_layout(self, layout):
        lo = self.layout()
        lo.addLayout(layout, lo.rowCount(), 0, 1, lo.columnCount())
        
    def _on_button(self, value):
        self.input_request.set_result(value)
        self.apply()
        self.accept()
    
    def reject(self):
        self.input_request.set_result(None)
        super(InputDialog, self).reject()
        
    def apply(self):        
        for w, field_name in self._w_to_field.items():
            value = w.get_value()
            try:
                value = eval(value)
            except:
                pass
            self.input_request.values[field_name] = value
        
    def get_inputs(self):
        return self.input_request
    
    def deleteLater(self):
        import logging
        logger = logging.getLogger('slop')

        for w in self._w_to_field.keys():
            try:
                w.deleteLater()
            except (AttributeError, TypeError):
                logger.warning('!!!!!!!!!  DIE FAILED', w)
        super(InputDialog, self).deleteLater()
