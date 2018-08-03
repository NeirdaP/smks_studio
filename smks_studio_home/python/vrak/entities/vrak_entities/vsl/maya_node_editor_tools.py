'''
Created on 11 oct. 2016

@author: dee
'''

print('Loading VSL Node Editor Tools ')

def _isClassified(node, classification):
    import maya.cmds #@UnresolvedImport
    type = maya.cmds.nodeType(node)
    classified = maya.cmds.getClassification(type, satisfies=classification)
    return classified


def addCustomNodeItemMenus(ned, node):    
    if _isClassified(node, 'shader'):
        _createShaderMenuItems(ned, node)
        
    elif _isClassified(node, 'texture'):
        _createTextureMenuItems(ned, node)

    elif _isClassified(node, 'utility'):
        _createUtilityMenuItems(ned, node)


def _createShaderMenuItems(ned, node):
    add_expose_menu_item(node)

def _createTextureMenuItems(ned, node):
    import maya.cmds #@UnresolvedImport

    if maya.cmds.nodeType(node) == 'file':
        add_expose_file_menu_item(node)
    else:
        add_expose_menu_item(node)

def _createUtilityMenuItems(ned, node):
    import maya.cmds #@UnresolvedImport

    if maya.cmds.nodeType(node) == 'VRayUserColor':
        add_extend_exposition_menu_item(node)
    else:
        add_expose_menu_item(node)

def add_expose_file_menu_item(node):
    import maya.cmds #@UnresolvedImport
    
    connected_user_color = maya.cmds.listConnections(node+'.outColor', type='VRayUserColor')
    print('____',connected_user_color)
    if not connected_user_color:
        maya.cmds.menuItem(label='Expose this file...', radialPosition='S', c=lambda bool, node=node:do_expose_file(node))
        maya.cmds.menuItem(divider=True)

def do_expose_file(node):
    import maya.cmds #@UnresolvedImport
    from qtpy import QtWidgets, QtCore

    # compute default expo_name
    connected_to = [ np for np in (maya.cmds.listConnections('%s.outColor'%node, plugs=True) or []) if not 'swatch' in np.lower() ]
    first_plug = connected_to[0].split('.', 1)[-1]
    expo_name = (first_plug.rsplit('.', 1)[-1])+'_file'
    
    dialog = QtWidgets.QDialog(None)
    dialog.setLayout(QtWidgets.QVBoxLayout())
    
    label = QtWidgets.QLabel('Expo Name', dialog)
    input = QtWidgets.QLineEdit(dialog)
    input.setText(expo_name)
    
    dialog.layout().addWidget(label)
    dialog.layout().addWidget(input)

    hlo = QtWidgets.QHBoxLayout()
    dialog.layout().addLayout(hlo)
    
    b = QtWidgets.QPushButton('Expose this file', dialog)
    b.clicked.connect(dialog.accept)
    hlo.addWidget(b)
    
    b = QtWidgets.QPushButton('Cancel', dialog)
    b.clicked.connect(dialog.reject)
    hlo.addWidget(b)
    
    ret = dialog.exec_()
    
    if not ret == dialog.Accepted:
        return

    expo_name = input.text().strip()
    dialog.deleteLater()
    
    # create the user color and connect it to each file usage
    user_color = maya.cmds.shadingNode('VRayUserColor', asUtility=True)
    maya.cmds.setAttr('%s.userAttribute'%(user_color,), expo_name, type="string")
    for plug in connected_to:
        maya.cmds.connectAttr('%s.outColor'%(user_color,), plug, force=True)
    
    # connect the file color to the user_color
    maya.cmds.connectAttr(node+'.outColor', user_color+'.color')

def add_extend_exposition_menu_item(node):
    import maya.cmds #@UnresolvedImport
    
    connected = maya.cmds.listConnections(node+'.color', source=True, destination=False)
    if not connected:
        maya.cmds.menuItem(label='Add a Image here', radialPosition='S', c=lambda bool, node=node:do_add_bitmap_to_expo(node))
        maya.cmds.menuItem(divider=True)

def do_add_bitmap_to_expo(node):
    import maya.cmds #@UnresolvedImport
    
    file = maya.cmds.shadingNode('file', asTexture=True)
    place2dTexture = maya.cmds.shadingNode('place2dTexture', asUtility=True)

    maya.cmds.connectAttr(place2dTexture+'.coverage', file+'.coverage', force=True)
    maya.cmds.connectAttr(place2dTexture+'.translateFrame', file+'.translateFrame', force=True)
    maya.cmds.connectAttr(place2dTexture+'.rotateFrame', file+'.rotateFrame', force=True)
    maya.cmds.connectAttr(place2dTexture+'.mirrorU', file+'.mirrorU', force=True)
    maya.cmds.connectAttr(place2dTexture+'.mirrorV', file+'.mirrorV', force=True)
    maya.cmds.connectAttr(place2dTexture+'.stagger', file+'.stagger', force=True)
    maya.cmds.connectAttr(place2dTexture+'.wrapU', file+'.wrapU', force=True)
    maya.cmds.connectAttr(place2dTexture+'.wrapV', file+'.wrapV', force=True)
    maya.cmds.connectAttr(place2dTexture+'.repeatUV', file+'.repeatUV', force=True)
    maya.cmds.connectAttr(place2dTexture+'.offset', file+'.offset', force=True)
    maya.cmds.connectAttr(place2dTexture+'.rotateUV', file+'.rotateUV', force=True)
    maya.cmds.connectAttr(place2dTexture+'.noiseUV', file+'.noiseUV', force=True)
    maya.cmds.connectAttr(place2dTexture+'.vertexUvOne', file+'.vertexUvOne', force=True)
    maya.cmds.connectAttr(place2dTexture+'.vertexUvTwo', file+'.vertexUvTwo', force=True)
    maya.cmds.connectAttr(place2dTexture+'.vertexUvThree', file+'.vertexUvThree', force=True)
    maya.cmds.connectAttr(place2dTexture+'.vertexCameraOne', file+'.vertexCameraOne', force=True)
    maya.cmds.connectAttr(place2dTexture+'.outUV', file+'.uv')
    maya.cmds.connectAttr(place2dTexture+'.outUvFilterSize', file+'.uvFilterSize')
    
    maya.cmds.connectAttr(file+'.outColor', node+'.color')
    
def add_expose_menu_item(node):
    import maya.cmds #@UnresolvedImport
    
    maya.cmds.menuItem(label='Expose attribute to VSL...', radialPosition='S', c=lambda bool, node=node:do_expose_dialog(node))
    maya.cmds.menuItem(divider=True)

def _get_node_attr_hierarchy(node):
    '''
    PS: FUCK MAYA for this SHIT !!!!
    '''
    import maya.cmds #@UnresolvedImport
    seen = set()
    ret = []
    
    already_connected = [ n.split('.', 1)[-1] for n in (maya.cmds.listConnections(node, connections=True) or [])[::2] ]
    for i in already_connected:
        print('  -', i)
    attrs = maya.cmds.listAttr(node, write=True, visible=True, connectable=True, multi=True) or []
    for attr in attrs:
        if attr in seen:
            continue
        if '].' in attr:
            continue
        child_attrs = [
            i for i in maya.cmds.listAttr(node+'.'+attr, write=True, visible=True, connectable=True) or []
            if i not in already_connected
        ]
        if child_attrs:
            seen = seen.union(child_attrs)
            group = child_attrs.pop(0)
            ret.append((group, child_attrs))
    return ret

def do_expose_dialog(node):
    import maya.cmds #@UnresolvedImport
    import fnmatch
    
    exclude_list = ('caching', 'nodeState')
    #attrs = maya.cmds.listAttr(node, write=True, visible=True, connectable=True, scalarAndArray=True)
    attrs = _get_node_attr_hierarchy(node)
    
    from qtpy import QtWidgets, QtCore
    
    dialog = QtWidgets.QDialog(None)
    dialog.setLayout(QtWidgets.QVBoxLayout())
    
    le = QtWidgets.QLineEdit(dialog)
    dialog.layout().addWidget(le)
    
    tree = QtWidgets.QTreeWidget(dialog)
    tree.setHeaderLabels(['Attribute', 'Expo Name'])
    tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
    def expose_default(item):
        item.setText(1, item.text(0))
    def item_menu(pos):
        item = tree.itemAt(pos)
        if item is None:
            return
        m = QtWidgets.QMenu(tree)
        m.addAction('Expose default', lambda item=item: expose_default(item))
        m.popup(tree.viewport().mapToGlobal(pos))
        
    tree.customContextMenuRequested.connect(item_menu)
    class NoEditDelegate(QtWidgets.QStyledItemDelegate):
        def createEditor(self, parent, option, index):
            return 0
    tree.setItemDelegateForColumn(0, NoEditDelegate(tree))

    dialog.layout().addWidget(tree)
    for grp, subs in attrs:
        #print grp, subs
        item = QtWidgets.QTreeWidgetItem(tree, [grp])
        item.setFlags(item.flags()|QtCore.Qt.ItemIsEditable)
        for sub in subs:
            subitem = QtWidgets.QTreeWidgetItem(item, [sub])
            subitem.setFlags(item.flags()|QtCore.Qt.ItemIsEditable)
    tree.resizeColumnToContents(0) 

    def update_tree_content():
        filter = le.text()
        if not '*' in filter:
            filter = '*%s*'%(filter,)
        root = tree.invisibleRootItem()
        child_count = root.childCount()
        for i in range(child_count):
            item = root.child(i)
            if not fnmatch.fnmatch(item.text(0), filter):
                item.setHidden(True)
            else:
                item.setHidden(False)
    le.textChanged.connect(update_tree_content)

    hlo = QtWidgets.QHBoxLayout()
    dialog.layout().addLayout(hlo)
    
    b = QtWidgets.QPushButton('Go!', dialog)
    b.clicked.connect(dialog.accept)
    hlo.addWidget(b)
    
    b = QtWidgets.QPushButton('Cancel', dialog)
    b.clicked.connect(dialog.reject)
    hlo.addWidget(b)
    
    ret = dialog.exec_()
    
    if not ret == dialog.Accepted:
        return
    
    # collect to expose
    to_expose = []
    for it in QtWidgets.QTreeWidgetItemIterator(tree):
        item = it.value()
        if item.text(1).strip():
            to_expose.append((item.text(0), item.text(1).strip()))

    dialog.deleteLater()
    
    for expo in to_expose:
        attr, expo_name = expo
        create_exposition(node, attr, expo_name)
        
def create_exposition(node, attr, expo_name):
    import maya.cmds #@UnresolvedImport
    print('Adding Exposition Node to', node, attr, '(as', expo_name, ')')
    cur_value = maya.cmds.getAttr(node+'.'+attr)
    user_color = maya.cmds.shadingNode('VRayUserColor', asUtility=True)
    maya.cmds.setAttr('%s.userAttribute'%(user_color,), expo_name, type="string")
    if isinstance(cur_value, list):
        maya.cmds.setAttr(user_color+'.color', *cur_value[0])
        maya.cmds.connectAttr('%s.outColor'%(user_color,), '%s.%s'%(node,attr))
    else:
        maya.cmds.setAttr(user_color+'.color.colorR', cur_value)
        maya.cmds.setAttr(user_color+'.color.colorG', 0)
        maya.cmds.setAttr(user_color+'.color.colorB', 0)
        maya.cmds.connectAttr('%s.outColorR'%(user_color,), '%s.%s'%(node,attr))    
    