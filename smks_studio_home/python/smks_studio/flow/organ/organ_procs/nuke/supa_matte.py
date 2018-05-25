'''

    Python module for the SMKS_Mattes group.

'''


'''

import smks_studio.organ.nuke.supa_matte as supa_matte

supa_matte.remove_supa_mattes_knobs(nuke.selectedNode())
reload(supa_matte)
supa_matte.convert_to_supa_mattes(nuke.selectedNode())



'''

import contextlib
import json

import nuke
from PySide import QtGui, QtCore


class SupaMattesData(object):

    SHAPE = 'shape' 
    MATERIAL = 'material' 
    SELECTION = 'selection' 
    
    MATTE_TYPES = (SHAPE, MATERIAL, SELECTION)
    
    def __init__(self):    
        super(SupaMattesData, self).__init__()
        
        self.names = {} # id: name
        self.names[self.SHAPE] = {}
        self.names[self.MATERIAL] = {}
        self.names[self.SELECTION] = {}
        
        self.ids = {}   # name: id
        self.ids[self.SHAPE] = {}
        self.ids[self.MATERIAL] = {}
        self.ids[self.SELECTION] = {}
                
        self._selected = [] # list of (type, name)
        
    @classmethod 
    def from_str(cls, str_value):
        supa_mattes_data = cls()
        
        if not str_value:
            return supa_mattes_data
        
        try:
            data = eval(str_value.replace('\\[', '['))
        except Exception, err:
            import traceback
            traceback.print_exc()
            raise Exception('Supa Mattes Data Corrupted: '+str(err))
        
        supa_mattes_data._selected = data.get('selected', [])
                
        return supa_mattes_data
    
    def to_str(self):
        d = {
            'selected': self._selected,
        }
        return repr(d).replace('[', '\\[')

    def update_names(self, node, progress):
        json_dump = node.metadata().get('exr/idCoverage/manifest', '{"shapes":{}, "materials":{}, "selections":{}}')
        manifest = json.loads(json_dump)
        
        self.names[self.SHAPE] = manifest['shapes']
        self.ids[self.SHAPE] = dict([ (v, k) for k, v in self.names[self.SHAPE].iteritems() ])
        
        self.names[self.MATERIAL] = manifest['materials']
        self.ids[self.MATERIAL] = dict([ (v, k) for k, v in self.names[self.MATERIAL].iteritems() ])
        
        self.names[self.SELECTION] = manifest['selections']
        self.ids[self.SELECTION] = dict([ (v, k) for k, v in self.names[self.SELECTION].iteritems() ])
    
        # also remove selected that are not in names:
        new_selected = []
        for t, n in self._selected:
            if n not in self.ids[t]:
                continue
            new_selected.append((t, n))
        self._selected = new_selected
        
    def add_selected(self, matte_type, matte_name):
        try:
            self._selected.index((matte_type, matte_name))
        except ValueError:
            self._selected.append((matte_type, matte_name))
        else:
            return # already in it
    
    def remove_selected(self, matte_type, matte_name):
        try:
            self._selected.remove((matte_type, matte_name))
        except ValueError:
            return
    
    def clear_selected(self):
        self._selected = []
        
    def get_selected(self):
        return iter(self._selected)
    
    def get_id(self, matte_type, matte_name):
        matte_id = self.ids[matte_type][matte_name]
        return int(matte_id)
    
    def get_name(self, matte_type, matte_id):
        #matte_id = str(int(matte_id))
        print '?????', matte_type, matte_id
        print '>>>>>', self.names[matte_type]
        try:
            return self.names[matte_type][matte_id]
        except KeyError:
            return '???'
    
    def get_names_around(self, matte_type, matte_id, threshold=50):
        # this is fucking ugly since the concept of 'id around other id' is a total nonsens.
        # but nuke.sample() is fucked up so until we implement our own we do that :/
        matte_id = int(matte_id) 
        names = self.names[matte_type]
        return [ n for i, n in names.iteritems() if abs(int(i)-matte_id) < threshold ]
    
    def get_nb_layers(self, node, matte_type):
        metanames = {
            self.SHAPE: 'exr/idCoverage/numShapeLayers',
            self.MATERIAL: 'exr/idCoverage/numMaterialLayers',
            self.SELECTION: 'exr/idCoverage/numSelectionLayers',
        }
        try:
            metaname = metanames[matte_type]
        except KeyError:
            raise ValueError('Unknown matte type: %r' % (matte_type,))
        
        return int(node.metadata().get(metaname, 0))
    
class SupaMattesWidget(QtGui.QWidget):
        
    _PROGRESS_TASK = None

    def __init__(self):
        super(SupaMattesWidget, self).__init__(None)
        
        self._auto_rebuild = True
        
        self._verbose = False
        self.node = None
        self.data = None
        
        self.setLayout(QtGui.QVBoxLayout())
        self.layout().setContentsMargins(0,0,0,0)
        #self.layout().setSpacing(2)
 
        # --------- Banner & status
        banner = QtGui.QLabel()
        banner.setAlignment(QtCore.Qt.AlignHCenter)
        banner.setText('<h1><font color=#440404>SUPA MATTES</font></h1>')
        self.layout().addWidget(banner)
        
        self.status_lb = QtGui.QLabel(self)
        self.layout().addWidget(self.status_lb)

        selected_lo = QtGui.QVBoxLayout()
        selected_lo.setSpacing(0)
        selected_lo.setContentsMargins(0,0,0,0)
        
        self.ids_menu = QtGui.QMenu('IDs Menu', self)
        self.shape_ids_menu = self.ids_menu.addMenu('Shapes')
        self.material_ids_menu = self.ids_menu.addMenu('Materials')
        self.selection_ids_menu = self.ids_menu.addMenu('Selections')
        a = self.ids_menu.addAction('[Refresh this list]')
        a.triggered.connect(self.on_refresh_ids)
        
        self.pick_button = QtGui.QPushButton('Pick Matte Content', self)
        self.pick_button.clicked.connect(self.on_pick_id)
        selected_lo.addWidget(self.pick_button)
        
        self.select_tb = QtGui.QToolButton(self)
        self.select_tb.setText('Toggle Matte Content')
        self.select_tb.setPopupMode(self.select_tb.InstantPopup)
        self.select_tb.setMenu(self.ids_menu)

        selected_lo.addWidget(self.select_tb)
        
        self.selected_list = QtGui.QListWidget(self)
        self.selected_list.setSelectionMode(self.selected_list.ExtendedSelection)
        self.selected_list.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.selected_list.itemDoubleClicked.connect(self.on_selected_dble_click)
        selected_lo.addWidget(self.selected_list)
 
        self.tools_menu = QtGui.QMenu() # keep a ref or it dies!
        self.tools_menu.addSeparator()
        
        self.tools_menu.addAction('Clear Selected Matte Content', self.on_clear_selected_in_list)
        self.tools_menu.addAction('Clear Matte Content', self.on_clear_selected)
        self.tools_menu.addSeparator()
        self.tools_menu.addAction('Toggle Verbose', self.on_toggle_verbose)
        self.tools_menu.addAction('Toggle Data Knob', self.on_toggle_data_visibility)
        
        self.tools_tb = QtGui.QToolButton(self)
        self.tools_tb.setText('Tools') 
        self.tools_tb.setPopupMode(QtGui.QToolButton.InstantPopup)
        self.tools_tb.setMenu(self.tools_menu)

        selected_lo.addWidget(self.tools_tb)

        self.layout().addLayout(selected_lo)

        self.rebuild_button = QtGui.QPushButton('(Re)Build Nodes', self)
        self.rebuild_button.clicked.connect(self.on_rebuild)
        self.layout().addWidget(self.rebuild_button)
        
        self.picker_frame = QtGui.QWidget(self)
        self.picker_frame.setLayout(QtGui.QVBoxLayout())
        b = QtGui.QPushButton('Move the picker, then click here.', self.picker_frame)
        b.clicked.connect(self.do_pick_id)
        self.picker_frame.layout().addWidget(b)
        
        self.picked_list = QtGui.QListWidget(self.picker_frame)
        self.picked_list.itemDoubleClicked.connect(self.picked_list_dbl_clicked)
        self.picked_list.setSelectionMode(self.picked_list.MultiSelection)
        self.picker_frame.layout().addWidget(self.picked_list)
        
        b = QtGui.QPushButton('Add selected to the Matte', self.picker_frame)
        b.clicked.connect(self.apply_picked)
        self.picker_frame.layout().addWidget(b)
        
        b = QtGui.QPushButton('Or Cancel')
        b.clicked.connect(self.toggle_picker)
        self.picker_frame.layout().addWidget(b)
        
        self.picker_frame.hide()
        self.layout().addWidget(self.picker_frame)
        
    def toggle_picker(self):
        if self.picker_frame.isVisible():
            self.node['picker'].setVisible(False)
            x, y = self.node['picker'].value()
            self.node['picker'].setValue((x+1, y)) # to force update in viewport
            self.picker_frame.hide()
            self.pick_button.show()
            self.select_tb.show()
            self.selected_list.show()
            self.tools_tb.show()
            self.rebuild_button.show()
        else:
            self.node['picker'].setVisible(True)
            x, y = self.node['picker'].value()
            self.node['picker'].setValue((x-1, y)) # to force update in viewport
            self.picker_frame.show()
            self.pick_button.hide()
            self.select_tb.hide()
            self.selected_list.hide()
            self.tools_tb.hide()
            self.rebuild_button.hide()
            
    def on_pick_id(self):
        self.toggle_picker()
    
    def do_pick_id(self):
        self.on_refresh_ids() # in case not yet done...
        
        x, y = self.node['picker'].value()
        input = self._find_node('Input', create=True)
        
        picked = []
        for matte_type in self.data.MATTE_TYPES:
            nb_layers = self.data.get_nb_layers(input, matte_type)
            for i in range(1, nb_layers+1):
                layer_name = 'other.%sID_%02d' % (
                    matte_type, i
                )
                value = nuke.sample(input, layer_name, x, y)
                print '#############', layer_name, value
                if value:
                    picked.append((matte_type, value))
        
        self.picked_list.clear()
        for t, v in picked:
            # nuke.sample does not return the real value but an approximated one (because IDs a big unsigned ints)
            # so:
            if 0:
                name = self.data.get_name(t, v)
                item = QtGui.QListWidgetItem('%s:%s' % (t,name), self.picked_list)
                item._picked = (t, name)
            else:
                names = self.data.get_names_around(t, v)
                for name in names:
                    item = QtGui.QListWidgetItem('%s:%s' % (t,name), self.picked_list)
                    item._picked = (t, name)
    
    def picked_list_dbl_clicked(self, item):
        matte_type, matte_name = item._picked
        self.data.add_selected(matte_type, matte_name)
        self.commit()
        self.update()
        self.toggle_picker()

    def apply_picked(self):
        items = self.picked_list.selectedItems()
        for item in items:
            matte_type, matte_name = item._picked
            self.data.add_selected(matte_type, matte_name)
        self.commit()
        self.update()
        self.toggle_picker()
            
    def on_refresh_ids(self):
        with self.excepted('Reading names from metadata'):
            with self.node:
                input_node = self._find_node('Input', create=True)
            self.data.update_names(input_node, self.progress)
            self.commit()
            self.update()
            self.stop_progress('Name list updated')
        
    def on_toggle_verbose(self):
        self._verbose = not self._verbose
        self.set_status('Verbose is now '+(self._verbose and 'On' or 'Off'))
    
    def on_toggle_data_visibility(self):
        if self.node['data'].visible():
            self.node['data'].setVisible(False)
        else:
            self.node['data'].setVisible(True)

    def progress(self, nb_step, step, msg):
        if self._PROGRESS_TASK is None:
            self._PROGRESS_TASK = nuke.ProgressTask("Supa Mattes "+self.node.name())
        self._PROGRESS_TASK.setMessage(msg)
        percent = (step*100)/nb_step
        str_progress = 'Supa Mattes %r Progress: %s (%s%%)' % (self.node.name(), msg, percent)
        self._PROGRESS_TASK.setProgress(percent)
        self.set_status(str_progress)
        
        if step == nb_step:
            self._PROGRESS_TASK = None
            
    def stop_progress(self, message='Done'):
        self.progress(1, 1, message)
    
    def set_status(self, txt):
        self.status_lb.setStyleSheet('')
        self.status_lb.setText(txt)

    def set_err_status(self, txt):
        self.status_lb.setStyleSheet('QLabel { border: 2px solid red; }')
        print 'Supa Read %r Error: %s' % (self.node.name(), txt)
        self.status_lb.setText(txt)

    def clear_status(self):
        self.set_status('')
        
    @contextlib.contextmanager
    def excepted(self, message=None):
        if message:
            self.set_status(message)
        try:
            yield
        except Exception, err:
            self.stop_progress()
            if self._verbose:
                import traceback
                self.set_err_status(traceback.format_exc())
            else:
                self.set_err_status('%s: Error: %s' % (message, err))

    def updateValue(self, *args, **kwargs):
        '''
        Called by nuke on node selection.
        '''
        node = nuke.thisNode()
        if node == nuke.root():
            return
        #print '-----updateValue--->', args, kwargs, node
        self.set_node(node)
        
    def set_node(self, node):
        print 'Loading node', node.name()
        self.node = node
        try:
            str_value = node['data'].value()
        except NameError:
            self.data = SupaMattesData()
            import traceback
            traceback.print_exc()
            print '(ERROR While reading node data)'
        else:
            try:
                self.data = SupaMattesData.from_str(str_value)
            except:
                import traceback
                traceback.print_exc()
                print '(ERROR While loading node data to SupaMattesData)'
                self.data = SupaMattesData()
        
        self.update()
        self.set_status(node.name())
                    
    def commit(self):
        str_value = self.data.to_str()
        self.node['data'].setValue(str_value)

    def _load_id_menu(self, menu, names_to_ids, matte_type):
        selected = set(self.data.get_selected())
        for matte_name in sorted(names_to_ids.values()):
            a = menu.addAction(matte_name)
            a.setCheckable(True)
            checked = (matte_type, matte_name) in selected
            a.setChecked(checked)
            a.toggled.connect(lambda checked, matte_name=matte_name: self.on_toggle_matte(checked, matte_type, matte_name))
            
    def update(self):
        self._update_names_menus()
        self._update_selected_list()

    def _update_names_menus(self):
        self.shape_ids_menu.clear()
        self._load_id_menu(self.shape_ids_menu, self.data.names[self.data.SHAPE], self.data.SHAPE)

        self.material_ids_menu.clear()
        self._load_id_menu(self.material_ids_menu, self.data.names[self.data.MATERIAL], self.data.MATERIAL)
        
        self.selection_ids_menu.clear()
        self._load_id_menu(self.selection_ids_menu, self.data.names[self.data.SELECTION], self.data.SELECTION)

    def _update_selected_list(self):
        self.selected_list.clear()
        for t, name in self.data.get_selected():
            item = QtGui.QListWidgetItem('%s:%s' % (t,name), self.selected_list)
            item._data = (t, name)
        if self._auto_rebuild:
            self.on_rebuild(refresh_ids=False)
    
    def on_selected_dble_click(self, item):
        matte_type, matte_name = item._data
        self.data.remove_selected(matte_type, matte_name)
        self.commit()
        self.update()
        
    def on_toggle_matte(self, on, matte_type, matte_name):
        if on:
            self.data.add_selected(matte_type, matte_name)
        else:
            self.data.remove_selected(matte_type, matte_name)
        self.commit()
        self._update_selected_list()

    def on_clear_selected_in_list(self):
        items = self.selected_list.selectedItems()
        for item in items:
            matte_type, matte_name = item._data
            self.data.remove_selected(matte_type, matte_name)
        self.commit()
        self.update()
        
    def on_clear_selected(self):
        self.data.clear_selected()
        self.commit()
        self.update()

    def _find_node(self, node_class, create=False):
        nodes = [ n for n in self.node.nodes() if n.Class() == node_class ]
        if not nodes:
            if not create:
                return None
            node = getattr(nuke.nodes, node_class)()
        else:
            node = nodes[0]
        return node
    
    def _get_extract_expression(self, expr_node, matte_type, matte_id):
        nb_layers = self.data.get_nb_layers(expr_node, matte_type)
        expr = '0'
        for i in range(1, nb_layers+1):
            expr += ' + (other.%sID_%02d == ID ? other.%sCoverage_%02d : 0)' % (
                matte_type, i, matte_type, i
            )
        return expr
        
    def _create_extract_nodes(self, matte_type, matte_name, input_node, merge_node):
        matte_id = self.data.get_id(matte_type, matte_name)
        
        expr = nuke.nodes.Expression()
        expr.setInput(0, input_node)
        i = merge_node.inputs()
        if i == 2:
            i = 3 # skip the mask input
        merge_node.setInput(i, expr)
        
        expr['label'].setValue(
            '%s: %s (ID: %r)' % (
                matte_type, matte_name, matte_id
            )
        )
        expression = self._get_extract_expression(expr, matte_type, matte_id)
        
        expr['temp_name0'].setValue('ID')
        expr['temp_expr0'].setValue(str(matte_id))        
        expr['expr0'].setValue(expression)
        expr['channel0'].setValue('rgb')
        expr['channel1'].setValue('')
        expr['channel2'].setValue('')
        expr['channel3'].setValue('')
        
    def on_rebuild(self, refresh_ids=True):
        # clear:
        for node in self.node.nodes():
            if node.Class() in ('Input', 'Output'):
                continue
            nuke.delete(node)
        
        if refresh_ids:
            self.on_refresh_ids()

        # build:
        with self.node:
            input = self._find_node('Input', create=True)
            merge = self._find_node('Merge', create=False)
            if merge is None:
                output = self._find_node('Output', create=True)
                merge = nuke.nodes.Merge2()
                merge['operation'].setValue('plus')
                output.setInput(0, merge)
            
            selected = [ i for i in self.data.get_selected() ] # need to bake the iterator to know if list is empty on not!
            if selected:
                for matte_type, matte_name in selected:
                    self._create_extract_nodes(matte_type, matte_name, input, merge)
            else:
                # connect the merge so that the input pass thru 
                merge.setInput(0, input)
                
class SupaMattesKnob(object):
    def makeUI(self):
        self.widget = SupaMattesWidget()
        return self.widget

def is_supa_mattes(node):
    return 'SUPA_MATTES_KNOB' in node.knobs()

def convert_to_supa_mattes(node):
    if not node.__class__.__name__ == 'Group':
        raise Exception('Can only convert a Group node to SupaMattes')
    
    picker_knob = nuke.XY_Knob('picker')
    picker_knob.setVisible(False)
    node.addKnob(picker_knob)
            
    supa_mattes_knob = nuke.PyCustom_Knob(
        'SUPA_MATTES_KNOB', "", "__import__(%r, fromlist=['smks_nuke']).SupaMattesKnob()"%(__name__,)
    )
    supa_mattes_knob.setFlag(nuke.STARTLINE)
    node.addKnob(supa_mattes_knob)
    
    data_knob = nuke.EvalString_Knob('data', 'data', '')
    data_knob.setVisible(False)
    node.addKnob(data_knob)
    
def remove_supa_mattes_knobs(node):
    for name in (
            'data', 
            'SUPA_MATTES_KNOB',
            'picker',
        ):
        try:
            k = node[name]
        except NameError:
            continue
        else:
            node.removeKnob(k)

def create_supa_mattes(name=None, data=None, inpanel=True):
    group = nuke.createNode("Group", inpanel=inpanel)
    convert_to_supa_mattes(group)
    if name is not None:
        group.setName(name.replace('-', '_').replace('.', '_').rsplit('/', 1)[-1])
    if data is not None:
        group['data'].setValue(data.to_str())
    return group

