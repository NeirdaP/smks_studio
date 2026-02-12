from PySide2 import QtWidgets, QtGui, QtCore
import os
import hou
import shutil
import math
import datetime

class NodeGroupWidget(QtWidgets.QWidget):
    def __init__(self,nodeGroupDir,NodeLib):
        super().__init__()
        self.wait = False
        self.NodeLib = NodeLib
        self.nodeGroupDir = nodeGroupDir
        self.nodeGroupFile = os.path.basename(self.nodeGroupDir)
        self.nodeGroupThumbnailPath = nodeGroupDir[:-4]+'jpg'
        self.nodeGroupDatePath = nodeGroupDir[:-4]+'txt'
        
        #self.setFixedWidth(250)
        #self.setFixedHeight(350)

        if '__OBJ__' == self.nodeGroupFile[:7]:
            self.context = 'OBJ'
        elif '__SOP__' == self.nodeGroupFile[:7]:
            self.context = 'SOP'
        elif '__VOP__' == self.nodeGroupFile[:7]:
            self.context = 'VOP'

        self.name = os.path.splitext(self.nodeGroupFile.replace('__'+self.context+'__',''))[0]

        self.layout = QtWidgets.QVBoxLayout()

        self.thumbnailPixmap = QtGui.QPixmap(self.nodeGroupThumbnailPath).scaledToWidth(250)
        self.thumbnailWidget = QtWidgets.QLabel('img')
        self.thumbnailWidget.setPixmap(self.thumbnailPixmap)

        self.layout.addWidget(self.thumbnailWidget)
        self.layout.addWidget(QtWidgets.QLabel('Context : '+self.context))
        self.layout.addWidget(QtWidgets.QLabel('Name : '+self.name))

        if os.path.exists(self.nodeGroupDatePath):
            date_file = open(self.nodeGroupDatePath,'r')
            date = date_file.read()
            date_file.close()
            self.layout.addWidget(QtWidgets.QLabel('Date : '+date))
        
        self.addToNetworkButton = QtWidgets.QPushButton('Add to network!')
        self.addToNetworkButton.pressed.connect(self.add_to_network)
        self.layout.addWidget(self.addToNetworkButton)

        self.removeNodesButton = QtWidgets.QPushButton("Remove nodes from library")
        self.removeNodesButton.pressed.connect(self.remove)
        self.layout.addWidget(self.removeNodesButton)

        self.setLayout(self.layout)

        self.setFixedWidth(250)
        self.setFixedHeight(350)

    def add_to_network(self):
        if self.wait:
            return
        
        main_editor = hou.ui.paneTabOfType(hou.paneTabType.NetworkEditor)
        cd = main_editor.pwd()
        category = cd.childTypeCategory().name()
        if category == 'Object':
            category = 'OBJ'
        if category == 'Sop':
            category = 'SOP'
        if category == 'Vop':
            category = 'VOP'

        if category != self.context:
            self.wait = True
            hou.ui.displayMessage("The main Network editor is currently in a "+category+" context so these "+self.context+" nodes cannot be copied, make sure you are in a "+self.context+" context.")
            self.wait = False
            return
        
        houdini_temp_dir = os.path.join(os.path.expanduser("~"),'AppData/Local/Temp/houdini_temp')

        if os.path.exists(self.nodeGroupDir):
            shutil.copy(self.nodeGroupDir, os.path.join(houdini_temp_dir, self.context+'_copy.cpio'))

            hou.pasteNodesFromClipboard(cd)



    def remove(self):
        if self.wait:
            return
        
        self.wait = True
        if not hou.ui.displayConfirmation("Are you sure you want to delete these nodes from the library",suppress = hou.confirmType.TopTerminateRemoteSession):
            self.wait = False
            return
        self.wait = False

        if 'NodeLib' in self.nodeGroupDir and self.nodeGroupDir[-4:]=='cpio' and os.path.exists(self.nodeGroupDir):
            os.remove(self.nodeGroupDir)
        if 'NodeLib' in self.nodeGroupThumbnailPath and self.nodeGroupThumbnailPath[-3:]=='jpg' and os.path.exists(self.nodeGroupThumbnailPath):
            os.remove(self.nodeGroupThumbnailPath)
        if 'NodeLib' in self.nodeGroupDatePath and self.nodeGroupDatePath[-3:]=='txt' and os.path.exists(self.nodeGroupDatePath):
            os.remove(self.nodeGroupDatePath)

        self.NodeLib.reset()


class ActionButtons(QtWidgets.QWidget):
    def __init__(self,NodeLib):
        super().__init__()
        self.wait = False

        self.NodeLib = NodeLib

        self.output_dir = os.path.join(os.path.expanduser("~"),'NodeLib')

        self.layout = QtWidgets.QHBoxLayout()

        self.addNodeButton = QtWidgets.QPushButton('Add selected nodes to library')
        self.addNodeButton.pressed.connect(self.addSelectedNodes)

        self.layout.addWidget(self.addNodeButton)

        self.setLayout(self.layout)

    def addSelectedNodes(self):
        if self.wait:
            return

        if not os.path.isdir(self.output_dir):
            os.mkdir(self.output_dir)
        selected_nodes = hou.selectedNodes()
        if len(selected_nodes)<1:
            self.wait = True
            hou.ui.displayMessage('No nodes selected to add')
            self.wait = False
            return
        
        context = selected_nodes[0].type().category().name()
        if context == 'Object':
            context = 'OBJ'
        elif context == 'Sop':
            context = 'SOP'
        elif context == 'Vop':
            context = 'VOP'
        else:
            self.wait = True
            hou.ui.displayMessage('Nodes copied from unsupported context')
            self.wait = False
            return
        
        self.wait = True
        node_group_name = hou.ui.readInput('Give a name to your nodes')[1]
        self.wait = False
        if node_group_name == '':
            return
        
        #would be valid but we don't want spaces in path
        if ' ' in node_group_name:
            self.wait = True
            hou.ui.displayMessage('Invalid name')
            self.wait = False
            return
        
        output_path = os.path.join(self.output_dir,'__'+context+'__'+node_group_name+'.cpio')
        
        if os.path.isfile(output_path):
            self.wait = True
            if hou.ui.displayCustomConfirmation('A node group with the name '+node_group_name+' already exists, do you want to overwrite these nodes group or cancel ?',buttons=("Overwrite","Cancel"),default_choice = 1, close_choice = 1, suppress=hou.confirmType.TopViewResults)==1:
                self.wait = False
                return
            self.wait = False
        #Try writing an empty file to see if path is ok
        try:
            tmp = open(output_path,'w')
            tmp.close()
        except:
            pass

        if not os.access(output_path,os.W_OK):
            self.wait = True
            hou.ui.displayMessage('Invalid name')
            self.wait = False
            return

        houdini_temp_dir = os.path.join(os.path.expanduser("~"),'AppData/Local/Temp/houdini_temp')

        hou.copyNodesToClipboard(selected_nodes)

        copy_file_path = os.path.join(houdini_temp_dir,context+'_copy.cpio')
        if os.path.exists(copy_file_path):
            shutil.copy(copy_file_path, output_path)

        file = open(output_path[:-4]+'txt','w')
        file.write(str(datetime.datetime.now()).split(".")[0])
        file.close()
        
        self.screenshot_nodes(selected_nodes,output_path[:-4]+'jpg')


        


    def screenshot_nodes(self,selected_nodes,output_path):
        desktop = hou.ui.curDesktop()
        pane = desktop.createFloatingPaneTab(hou.paneTabType.NetworkEditor,immediate = True)
        pane.cd(selected_nodes[0].parent().path())
        bounding_region = pane.itemRect(selected_nodes[0])

        for x in range(len(selected_nodes)-1):
            bounding_region.enlargeToContain(pane.itemRect(selected_nodes[x+1]))

        bounding_region.expand(hou.Vector2(1,1))

        pane.setVisibleBounds(bounding_region,set_center_when_scale_rejected=True)

        for node in selected_nodes:
            node.setSelected(True, clear_all_selected=False)

        self.widget = hou.qt.floatingPanelWindow(pane.floatingPanel())

        self.pane = pane
        self.screenshot_output_path = output_path
        QtCore.QTimer.singleShot(100,self.finish_screenshot)

    def finish_screenshot(self):
        widget_geo = self.widget.geometry()
        screen = self.widget.windowHandle().screen()
        screen_geo = screen.geometry()
        screenshot = screen.grabWindow(0, widget_geo.x() - screen_geo.x(), widget_geo.y() - screen_geo.y() + 60, widget_geo.width(), widget_geo.height()-60)
        screenshot.save(self.screenshot_output_path,'jpg')
        self.pane.floatingPanel().close()
        
        #reset grid
        self.NodeLib.reset()


class NodesGrid(QtWidgets.QScrollArea):
    def __init__(self,NodeLib):
        super().__init__()

        self.NodeLib = NodeLib

        self.layout = hou.qt.GridLayout()

        self.output_dir = os.path.join(os.path.expanduser("~"),'NodeLib')

        self.item_per_row = math.floor(self.NodeLib.width()/300)

        self.reset_grid()

        #self.setLayout(self.layout)
        w = QtWidgets.QWidget()
        w.setLayout(self.layout)
        self.setWidget(w)

        #self.setMinimumWidth(300*3)

    def reset_grid(self):

        for i in reversed(range(self.layout.count())):
            widget = self.layout.itemAt(i).widget()
            self.layout.removeWidget(widget)
            widget.deleteLater()
        


        #no enumerate since there are img files too (and txt for date)
        i=0
        for file in os.listdir(self.output_dir):
            if file[-3:]=='jpg' or file[-3:]=='txt':
                continue
            self.layout.addWidget(NodeGroupWidget(os.path.join(self.output_dir,file),self.NodeLib),math.floor(i/self.item_per_row),i%self.item_per_row)
            i+=1

        for i in range(self.layout.columnCount()):
            self.layout.setColumnMinimumWidth(i,250)

    def resize(self,w):
        if self.item_per_row != math.floor(w/300):
            self.NodeLib.reset()


class NodeLibWidget(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()

        self.layout = QtWidgets.QVBoxLayout()

        self.nodesGrid = NodesGrid(self)

        self.layout.addWidget(ActionButtons(self))
        
        self.layout.addWidget(self.nodesGrid)

        self.setLayout(self.layout)


    def reset(self):
        self.layout.removeWidget(self.nodesGrid)
        self.nodesGrid.deleteLater()
        self.nodesGrid = NodesGrid(self)
        self.layout.addWidget(self.nodesGrid)

    def resizeEvent(self,e):
        self.nodesGrid.resize(self.width())




