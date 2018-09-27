


from ...app.view import ViewMixin

from ..qt import QtCore, QtWidgets


class TreeItem(QtWidgets.QTreeWidgetItem):
    
    def __init__(self, parent, list_name, item_id):
        super(TreeItem, self).__init__(parent)
        self.list_name = list_name
        self.item_id = item_id
        
        self.setText(0, item_id)
    
class WizardPage(QtWidgets.QWidget):
    
    def __init__(self, view):
        super(WizardPage, self).__init__(view)
        self.setLayout(QtWidgets.QVBoxLayout())
        self.view = view
        self.wizard = None
        
        self._title_label = QtWidgets.QLabel(self)
        self.layout().addWidget(self._title_label)
        self.splitter = QtWidgets.QSplitter(self)
        self.layout().addWidget(self.splitter)
        self.layout().addStretch()

    def load_wizard(self, wizard):
        self.wizard = wizard
        
        self.set_title(self.wizard.update_page())
        self.load_actions(self.wizard.get_page_actions())
        for list_name in self.wizard.get_page_lists():
            self.load_list(list_name, self.wizard.get_page_items(list_name))
        
    def set_title(self, title):
        self._title_label.setText(title)
        
    def load_actions(self, actions, cb=None):
        if actions is None:
            return
        parent = QtWidgets.QWidget()
        parent.setLayout(QtWidgets.QVBoxLayout())
        self.splitter.addWidget(parent)
        
        cb = cb or self._on_page_action
        for name, label in actions:
            if name is None:
                b = QtWidgets.QLabel(parent, label)
            else:
                b = QtWidgets.QPushButton(parent)
                b.setText(label)
                b.clicked.connect(lambda cb=cb, n=name: self._on_page_action(n))
            parent.layout().addWidget(b)

        parent.layout().addStretch()

    def load_list(self, list_name, list_items):
        parent = QtWidgets.QWidget()
        parent.setLayout(QtWidgets.QVBoxLayout())
        self.splitter.addWidget(parent)
        
        tree = QtWidgets.QTreeWidget(parent)
        tree.setHeaderLabel(list_name)
        tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        tree.customContextMenuRequested.connect(lambda pos, t=tree, ln=list_name:self._on_list_menu(tree, list_name, pos))
        parent.layout().addWidget(tree)
        
        for item_id in list_items:
            TreeItem(tree, list_name, item_id)
    
    def _on_list_menu(self, tree, list_name, pos):
        item = tree.itemAt(pos)
        if item is None:
            self.show_item_menu(self.wizard.get_page_list_actions(list_name), list_name, None)
        else:
            self.show_item_menu(self.wizard.get_page_item_action(list_name, item.item_id), list_name, item.item_id)
            
    def _on_page_action(self, action_name):
        try:
            result = self.wizard.do_page_action(action_name)
        except:
            self.view.show_error(action_name)
        self.view.reload()
    
    def show_item_menu(self, actions, list_name, item_id):
        m = QtWidgets.QMenu()
        for name, label in actions:
            a = m.addAction(label)
            a.triggered.connect(lambda ln=list_name, iid=item_id, an=name: self._on_list_item_action(ln, iid, an))
        m.exec_(QtWidgets.QCursor.pos())
        
    def _on_list_item_action(self, list_name, item_id, action_name):
        self.wizard.do_page_item_action(list_name, item_id, action_name)
        
class WizardView(QtWidgets.QWidget, ViewMixin):

    def __init__(self, app, parent):
        QtWidgets.QWidget.__init__(self, parent)
        ViewMixin.__init__(self, app)
        self.set_view_title('Wizard')
        
        self._wizard = None
        self._page = None
        
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().setContentsMargins(0,0,0,0)
        
        self.setMinimumSize(QtCore.QSize(100,100))
        
    def showEvent(self, event):
        self.reset()
        
    def receive_event(self, event):
        if not self.isVisible():
            return
        print('### WIZARD VIEW RECEIVES EVENT', event.event_type, event.data_id, event.data, 'FROM', event.source)

        if event.event_type == 'RESET' and event.data_id in ('stage', 'Scene'):
            # Reset occurs when the whole content is invalidated
            # An update of item.current should follow soon.
            self.reset()
        
    def reset(self):
        self._clear()
        self._load_wizard()
    
    def reload(self):
        self._clear()
        self._page.load_wizard(self._wizard)
        
    def _clear(self):
        loi = self.layout().takeAt(0)
        while loi:
            w = loi.widget()
            if w is not None:
                w.deleteLater()
            loi = self.layout().takeAt(0)
            
        if self._page is not None:
            self._page = None
            
        self._page = WizardPage(self)
        self.layout().addWidget(self._page, QtCore.Qt.AlignCenter)
        self.layout().addStretch(1)
        
    def _load_wizard(self):
        if not self.app.has_gui:
            raise Exception('No Wizard Available w/o GUI !')
        
        self._wizard = self.app.plugins().get_wizard()
        if self._wizard is None:
            self._page.set_title("No Wizard found...")
        else:
            self._page.load_wizard(self._wizard)
    
    def show_error(self, action_name):
        import traceback
        err = traceback.format_exc()
        self._clear()
        self._page.set_title(err)
        self._page.load_actions((('retry', 'Retry'),))
        
        self._page.load_actions((('reset', 'Reset'),), cb=lambda x:self.reset)
        
        