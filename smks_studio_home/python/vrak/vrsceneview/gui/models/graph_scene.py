'''


'''

from ..qt import QtWidgets, QtCore, QtGui

class Button(QtWidgets.QGraphicsRectItem):

    def __init__(self, x, y, parent=None, callback=None):
        w = h = 15
        super(Button, self).__init__(x, y, w, h, parent)
        self.callback = callback

    def mousePressEvent(self, event):
        if self.callback is not None:
            self.callback()
            return #True
        return #False

class ParamLabel(QtWidgets.QGraphicsItemGroup):
    
    def __init__(self, param_name, param_data, x, y, parent):
        super(ParamLabel, self).__init__(parent)
        self.setPos(x, y)
        
        self._margin = 5
        
        self.data = param_data
        self._label = QtWidgets.QGraphicsSimpleTextItem('%s = %r' % (param_name, self.data.get('value')[:20]), self)
        self.addToGroup(self._label)
        
        #QtWidgets.QGraphicsRectItem(self.boundingRect(), self)
        rect = self._label.boundingRect()
        h = rect.height()
        w = rect.width()
        
        self._label.setPos(h+self._margin, 0)
        
        self._in_port = QtWidgets.QGraphicsEllipseItem(0, 0, h, h, self)
        self._in_port.setBrush(QtGui.QBrush())
        self.addToGroup(self._in_port)
        if self.data['has_input']:
            self._in_port.setBrush(QtGui.QColor('#FF00FF'))
            
        self._out_port = QtWidgets.QGraphicsEllipseItem(h+w+2*self._margin, 0, h, h, self)
        self._out_port.setBrush(QtGui.QBrush())
        self.addToGroup(self._out_port)
        if self.data['has_output']:
            self._out_port.setBrush(QtGui.QColor('#FFFF00'))
            
    def set_width(self, width):
        if self._out_port is not None:
            rect = self._label.boundingRect()
            h = rect.height()
            #self._out_port.setRect(width-h-2*self._margin, 0, h, h)
            self._out_port.setRect(0, 0, h, h)
            self._out_port.setPos(width-h-2*self._margin, 0)
            
    def in_port(self):
        return self._in_port
    
    def out_port(self):
        return self._out_port


class GraphNode(QtWidgets.QGraphicsItemGroup):

    def __init__(self, node_id, parent=None):
        super(GraphNode, self).__init__(parent)
        self.setHandlesChildEvents(False)

        self._origin = QtCore.QRectF(0, 0, 1, 1) # used to compute boundingRect
        
        self._shape = QtWidgets.QGraphicsRectItem(0, 0, 50, 50, self)
        self._shape.setFlags(self.ItemIsMovable)
        self._shape.installSceneEventFilter(self)

        #NB: this one must be build AFTER the _shape is known
        self._layout_origin_indicator = DrawBoundingRect(self, self)
        
        self.addToGroup(self._shape)
        
        self._node_id = node_id
        self._data = {'label':'label', 'color':'#FF0000', 'params':(), }
        self._input_connection_items = []
        self._output_connection_items = []
        
        self._margin = 5
        
        self._open_rect = QtCore.QRectF()
        self._closed_rect = QtCore.QRectF()
        self._expanded = False

        self._b = Button(5, 5, self._shape, self.toggle)
        self._label = QtWidgets.QGraphicsSimpleTextItem('TEST', self._shape)
        self._label.setPos(25, 5)
        
        self._params_group = QtWidgets.QGraphicsItemGroup(self._shape)
        self._param_name_to_label = {}
            
        self._layouting = False
        self._branch_height = 0
        self._node_id_to_node_item = {}
        self._connection_items = {}
        self._leaf_items = []
        self._root_items = []

    def _query_data(self):
        return {
            'label': self._node_id, 
            'color':'#0088FF', 
            'params':(
                ('param_1',{'value':1, 'has_input':False, 'has_output':False}),
                ('param_2',{'value':2, 'has_input':True, 'has_output':False}),
                ('some_parameter',{'value':18, 'has_input':False, 'has_output':True}),
                ('other_value',{'value':'test', 'has_input':True, 'has_output':True}),
                ('color',{'value':'red', 'has_input':True, 'has_output':True}),
            )
        }

    def add_input_connection_item(self, connection_item):
        self._input_connection_items.append(connection_item)
    
    def add_output_connection_item(self, connection_item):
        self._output_connection_items.append(connection_item)
        
    def load(self):
        self._data = self._query_data()
        self._update()

    def _update(self):
        # --- Set Label and Style
        shape_color = QtGui.QColor(self.color())
        self._label.setText(self.label())
        if shape_color.lightness() > 128:
            self._label.setBrush(shape_color.darker(400))
        else:
            self._label.setBrush(shape_color.lighter(200))
            
        tt = self._data.get('label')
        nt = self.node_type()
        if nt:
            tt = nt+'\n'+tt
        self._label.setToolTip(tt)
        
        label_br = self._label.boundingRect()
        th = label_br.height()
        self._label.setPos(2*self._margin+th, self._margin)
        
        self._b.setRect(self._margin, self._margin, th, th)
        
        
        self._shape.setBrush(shape_color)

        # --- Store closed rect
        #rect = self._label.boundingRect().translated(self._label.pos()).adjusted(0,0,self._margin,0)
        #self._closed_rect = rect.united(self._b.boundingRect().adjusted(-self._margin,-self._margin,self._margin,self._margin))
        
        rect = self._shape.mapRectFromItem(self._label, self._label.boundingRect())
        rect = rect.united(self._shape.mapRectFromItem(self._b, self._b.boundingRect()))
        rect.adjust(-self._margin,-self._margin,self._margin,self._margin)
        self._closed_rect = rect
        
        # --- Refresh Param Labels
        # clear:
        scene = self.scene()
        items = self._params_group.childItems()
        [ scene.removeItem(i) for i in items ]
        self._param_name_to_label.clear()
        for i in items:
            del i
        # build new:
        y = self._closed_rect.height()+self._margin
        for param in self.params():
            name, data = param
            param_label = ParamLabel(name, data, self._margin, y, self._shape)
            self._param_name_to_label[name] = param_label
            self._params_group.addToGroup(param_label)
            y += param_label.boundingRect().height()+self._margin
        
        # --- Store open rect
        content_rect = self._shape.mapRectFromItem(self._params_group, self._params_group.boundingRect()).adjusted(0,0,self._margin, self._margin)
        self._open_rect = self._closed_rect.united(content_rect)

        # --- Move Param Label ports and hide label if closed:
        for param_label in self._param_name_to_label.values():
            param_label.set_width(self._open_rect.width())
                        
        # needed to update the boundingRect()
        self.removeFromGroup(self._shape)
        self.addToGroup(self._shape)
        
        self._branch_height = 0
        
        self._update_shape()

    def _update_shape(self):
        if not self._expanded:
            [ i.hide() for i in self._params_group.childItems() ]
            self._shape.setRect(self._closed_rect)
        else:
            [ i.show() for i in self._params_group.childItems() ]
            self._shape.setRect(self._open_rect)
        self._layout_origin_indicator.update()

    def sceneEventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.GraphicsSceneMousePress:
            self._layout_origin_indicator.setVisible(True)
            
        elif event.type() == QtCore.QEvent.GraphicsSceneMouseRelease:
            self._layout_origin_indicator.setVisible(False)
            
        elif event.type() == QtCore.QEvent.GraphicsSceneMouseMove:
            for connection_item in self._input_connection_items+self._output_connection_items: 
                connection_item.update_points()
                
        return super(GraphNode, self).sceneEventFilter(watched, event)

    def has_children(self):
        return True
    
    def is_leaf(self):
        return not self._input_connection_items
    
    def is_root(self):
        return not self._output_connection_items
    
    def label(self):
        label = self._data.get('label')
        max_len = 100
        cutted_label = label[-max_len:]
        try:
            cutted_label[max_len-1]
        except:
            pass
        else:
            cutted_label = '...'+cutted_label
        return cutted_label

    def node_type(self):
        return self._data.get('type')
    
    def color(self):
        return self._data.get('color')

    def params(self):
        return self._data.get('params', ())

    def toggle(self):
        self._expanded = not self._expanded
        self._update_shape()
        self.parentItem().layout()

    def param_in_pos(self, param_name, for_item):
        if param_name is None or not self._expanded:
            return self._shape.mapToItem(for_item, QtCore.QPointF(0, 2*self._margin))
        
        param_label = self._param_name_to_label.get(param_name)
        port = param_label.in_port()
        return port.mapToItem(for_item, port.boundingRect().center())
    
    def param_out_pos(self, param_name, for_item):
        if param_name is None or not self._expanded:
            return self._shape.mapToItem(for_item, QtCore.QPointF(self._shape.boundingRect().width(), 2*self._margin))

        param_label = self._param_name_to_label.get(param_name)
        port = param_label.out_port()
        return port.mapToItem(for_item, port.boundingRect().center())
    
    def begin_layout(self):
        self._layouting = True
        for connection_item in self._output_connection_items:
            connection_item.begin_layout()
    
    def layout_size(self):
        if not self._layouting:
            return True
        
        self._branch_height = 0
        for connection_item in self._output_connection_items:
            if not connection_item.layout_size():
                self._branch_height += connection_item.branch_height()
        self._branch_height = max(self.boundingRect().height(), self._branch_height)

        self._layouting = False
        
    def layout_pos(self, x, y):
        if not self._layouting:
            return True
        
        self.setPos(x, y)
        
        x = x+self.boundingRect().width()
        y = y
        for connection_item in self._output_connection_items:
            if not connection_item.layout_pos(x, y):
                y += connection_item.branch_height()

        self._layouting = False
        
    def branch_height(self):
        return self._branch_height+20
    
    def boundingRect(self):
        '''
        overriden to return the shape bounding rect
        (so that it is always up to date dans take visibility into account.
        '''
        return self._shape.boundingRect()
        
class GraphConnection(QtWidgets.QGraphicsPathItem):
    
    def __init__(self, from_node_item, from_param_name, to_node_item, to_param_name, parent):
        super(GraphConnection, self).__init__(parent)
        color = from_node_item.color()
        self.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(color)), 2))
        
        self._layouting = False
        
        self._width = 50
        self._tension_vect = QtCore.QPointF(self._width/2.0, 0)
        
        self._from_node_item = from_node_item
        self._from_param_name = from_param_name
        self._to_node_item = to_node_item
        self._to_param_name = to_param_name
        
        self._from_node_item.add_output_connection_item(self)
        self._to_node_item.add_input_connection_item(self)

    def begin_layout(self):
        self._layouting = True
        self._to_node_item.begin_layout()
    
    def update_points(self):
        from_pos = self._from_node_item.param_out_pos(self._from_param_name, self)
        to_pos = self._to_node_item.param_in_pos(self._to_param_name, self)
        
        tension_vect = QtCore.QPointF(abs(to_pos.x()-from_pos.x())/2.0, 0)
        
        path = QtGui.QPainterPath(from_pos)
        path.cubicTo(from_pos+tension_vect, to_pos-tension_vect, to_pos)
        
        self.setPath(path)

    def layout_size(self):
        return self._to_node_item.layout_size()
        
    def layout_pos(self, x, y):
        if not self._layouting:
            return True
        
        ret = self._to_node_item.layout_pos(x+self._width, y)
        
        self.update_points()

        self._layouting = False
        
        return ret
            
    def branch_height(self):
        return self._to_node_item.branch_height()

class DrawBoundingRect(QtWidgets.QGraphicsRectItem):
    
    def __init__(self, pointed_item, parent):
        super(DrawBoundingRect, self).__init__(parent)
        self.pointed_item = pointed_item
        #self.setPen(QtGui.QPen(QtGui.QColor('#000000'), 1, QtCore.Qt.DotLine))
        pen = self.pen()
        pen.setStyle(QtCore.Qt.DotLine)
        pen.setColor(QtGui.QColor('#880000'))
        self.setPen(pen)
        
        self.pointed_item.installSceneEventFilter(self)

        self.update()
    
    def toggle_visible(self):
        self.setVisible(not self.isVisible())
        
    def update(self):
        self.setRect(self.mapRectFromItem(self.pointed_item, self.pointed_item.boundingRect()))

    def sceneEventFilter(self, watched, event):
        self.update()
        return False

class RootNode(QtWidgets.QGraphicsRectItem):

    def __init__(self, scene):
        super(RootNode, self).__init__(0, 0, 100, 100)
        
        self._use_focus_ids = True
        self._focus_node_ids = set()

        scene.addItem(self)
        
        self._node_item_to_node_id = {}
        # NB: all other attributes are declared in clear()
        self._node_item_to_node_id = {}
        self._node_id_to_node_item = {}

        self._connection_items = []

        self._leaf_items = []
        self._root_items = []

    def _query_node_ids(self):
        raise NotImplementedError
    
    def get_node_ids(self):
        return self._query_node_ids()
    
    def _query_graphed_node_ids(self):
        raise NotImplementedError
    
    def get_graphed_node_ids(self):
        if self._use_focus_ids:
            return self._query_graphed_node_ids()
        return self._query_node_ids()
    
    def _query_graphed_connections(self):
        raise NotImplementedError
    
    def get_connections(self, node_ids):
        return self._query_connections(node_ids)
    
    def _create_node_item(self, node_id, parent):
        return GraphNode(node_id, parent)

    def use_focus_ids(self):
        return self._use_focus_ids

    def set_use_focus_ids(self, b):
        if b == self._use_focus_ids:
            return
        self._use_focus_ids = b
        self.load()
        
    def set_focus_node_ids(self, node_ids):
        self._focus_node_ids = set(node_ids)
        self.load()
    
    def add_focus_node_id(self, node_id):
        node_ids = self._focus_node_ids
        node_ids.add(node_id)
        self.set_focus_node_ids(node_ids)

    def remove_focus_node_id(self, node_id):
        node_ids = self._focus_node_ids
        node_ids.remove(node_id)
        self.set_focus_node_ids(node_ids)

    def get_focus_node_ids(self):
        return sorted(self._focus_node_ids)
    
    def clear(self):
        if self._node_item_to_node_id:
            scene = self.scene()
            for node_item in self._node_item_to_node_id.keys():
                scene.removeItem(node_item)
            
            for connection_item in self._connection_items:
                scene.removeItem(connection_item)
                
        self._node_item_to_node_id = {}
        self._node_id_to_node_item = {}
        
        self._connection_items = []
        
        self._leaf_items = []
        self._root_items = []

    def load(self):
        self.clear()
        
        node_ids = self.get_graphed_node_ids()
        for node_id in node_ids:
            node_item = self._create_node_item(node_id, self)
            self._node_item_to_node_id[node_item] = node_id
            self._node_id_to_node_item[node_id] = node_item
            node_item.load()
                    
        for connection in self.get_connections(node_ids):
            (from_node_id, from_param_name), (to_node_id, to_param_name) = connection
            from_node = self.get_node_item(from_node_id)
            if from_node is None:
                # not graphed
                continue
            to_node = self.get_node_item(to_node_id)
            if to_node is None:
                # not graphed
                continue            
            connection_item = GraphConnection(from_node, from_param_name, to_node, to_param_name, self)
            self._connection_items.append(connection_item)

        self._leaf_items = [i for i in self._node_item_to_node_id.keys() if i.is_leaf()]
        sorted(self._leaf_items, key=lambda a: (a.node_type(), a.label()))
        
        self._root_items = [ i for i in self._node_item_to_node_id.keys() if i.is_root() ]
        sorted(self._root_items, key=lambda a: (a.node_type(), a.label()))
        
        self.layout()
    
    def get_node_item(self, node_id):
        return self._node_id_to_node_item.get(node_id)
    
    def layout(self):
        node_items = self._node_item_to_node_id.keys()
                
        [ node_item.begin_layout() for node_item in node_items ]
        for node_item in self._leaf_items:
            node_item.layout_size()

        [ node_item.begin_layout() for node_item in node_items ]        
        x = 0
        y = 0
        for node_item in self._leaf_items:
            node_item.layout_pos(x, y)
            y += node_item.branch_height()


class GraphScene(QtWidgets.QGraphicsScene):

    def __init__(self):
        super(GraphScene, self).__init__()
        self._root = self._create_root()

    def _create_root(self):
        return RootNode(self)
    
    def load(self):
        self._root.load()
        
    def get_node_ids(self, parent_node_id):
        if self._root is None:
            return []
        
        if parent_node_id:
            return [] # deep graph not yet implemented
        
        return self._root.get_node_ids()
    
    def use_focus_ids(self):
        return self._root.use_focus_ids()
    
    def set_use_focus_ids(self, b):
        self._root.set_use_focus_ids(b)
    
    def add_focus_node_id(self, node_id):
        self._root.add_focus_node_id(node_id)
        
    def remove_focus_node_id(self, node_id):
        self._root.remove_focus_node_id(node_id)
        
    def set_focus_node_ids(self, node_ids):
        self._root.set_focus_node_ids(node_ids)
    
    def get_focus_node_ids(self):
        return self._root.get_focus_node_ids()




#
#
#            TEST IMP
#
#

class TestGraphNode(GraphNode):
    pass

class TestRootNode(RootNode):
    
    def __init__(self, scene):
        super(TestRootNode, self).__init__(scene)
        self._graph = (
            (('Node1', None), ('Node2', 'param_1')),
            (('Node1', None), ('Node2', 'param_2')),
            (('Node1', 'param_1'), ('Node4', 'param_2')),
            (('Node4', 'color'), ('Node3', 'param_2')),
        )
        
    def _query_node_ids(self):
        node_ids = set()
        for ((a,b),(c,d)) in self._graph:
            node_ids.add(a)
            node_ids.add(c)
        return sorted(node_ids)
    
    def _query_graphed_node_ids(self):
        node_ids = set()
        focus_node_ids = self.get_focus_node_ids()
        node_ids = node_ids.union(focus_node_ids)
        for ((a,b), (c,d)) in self._graph:
            if a in focus_node_ids or c in focus_node_ids:
                node_ids.add(a)
                node_ids.add(c)
        return sorted(node_ids)
    
    def _query_connections(self, node_ids):
        connections = []
        for connection in self._graph:
            ((a,b), (c,d)) = connection
            if a in node_ids or c in node_ids:
                connections.append(connection)
        return connections

    def _create_node_item(self, node_id, parent):
        return TestGraphNode(node_id, parent)

class TestGraphScene(GraphScene):

    def _create_root(self):
        return TestRootNode(self)
