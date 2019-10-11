'''



'''

from ..qt import QtCore, QtWidgets, QtGui, _deal_with_pyqt_variant


class ItemDelegate(QtWidgets.QStyledItemDelegate):
    
    def __init__(self, app, parent):
        super(ItemDelegate, self).__init__(parent)
        self.app = app
        
        self._extra_margin = QtCore.QSize(6,6)
        
    def sizeHint(self, option, index):
        size = super(ItemDelegate, self).sizeHint(option, index)
        return size + self._extra_margin

    def paint(self, painter, item_option, index):
        tree_widget = self.parent()
        item_option = QtWidgets.QStyleOptionViewItem(item_option)
        widget = None

        try:
            widget = item_option.widget
        except AttributeError:
            pass
        self.initStyleOption(item_option, index)
        widget = widget or tree_widget
        style = widget.style() if widget else QtWidgets.QApplication.style()

        check_state = index.internalPointer().check_state(index.column())
        focus_option = QtWidgets.QStyleOptionFocusRect()
        if bool(item_option.state & QtWidgets.QStyle.State_HasFocus):
            focus_option.rect = item_option.rect
            focus_option.state = item_option.state | QtWidgets.QStyle.State_KeyboardFocusChange

        if check_state is not None:
            option = QtWidgets.QStyleOptionButton()

            option.state = item_option.state | (style.State_On if check_state else style.State_Off)
            option.rect = style.subElementRect(QtWidgets.QStyle.SE_CheckBoxIndicator, item_option, widget)
            option.palette = item_option.palette

            style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
            style.drawPrimitive(QtWidgets.QStyle.PE_IndicatorCheckBox, option, painter, widget)
            style.drawPrimitive(QtWidgets.QStyle.PE_FrameFocusRect, focus_option, painter, tree_widget)
            return
        super(ItemDelegate, self).paint(painter, item_option, index)
    
    def createEditor(self, parent, option, index):
        item = index.internalPointer()
        editor_type = item.get_editor_type(index.column())
        if editor_type is None:
            return None
        
        # This will return a default one if 'editor_type' could not be found:
        # (or non if no default was set)
        editor = self.app.plugins().get_value_editor(editor_type, self.app, parent)
        return editor
    
    def setEditorData(self, editor, index):
        #editor = self._get_editor(editor_widget)
        try:
            editor.set_value
        except AttributeError:
            raise Exception('SET EDITOR DATA ON INVALID EDITOR') 
        else:
            value = index.data(QtCore.Qt.EditRole)
            value = _deal_with_pyqt_variant(value)
            editor.set_value(value) # might popup a dialog
            
    def setModelData(self, editor, model, index):
        try:
            value = editor.get_value() # might popup a dialog
        except AttributeError:
            import traceback
            traceback.print_exc()
            # we dont support default editor anymore:
            raise Exception('GET EDITOR DATA ON INVALID EDITOR') 
            #super(ItemDelegate, self).setModelData(editor, model, index)
        else:
            value = _deal_with_pyqt_variant(value)
            model.setData(index, value, QtCore.Qt.EditRole)
        return 

