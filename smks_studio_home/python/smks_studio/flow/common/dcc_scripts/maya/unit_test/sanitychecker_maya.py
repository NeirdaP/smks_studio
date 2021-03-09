
import logging
logger = logging.getLogger(__name__)

import maya.cmds as cmds
import smks_studio.flow.common.dcc_scripts.maya.utils as mutils
import smks_studio.flow.common.dcc_scripts.maya.unit_test.sanitychecker as sc
import smks_studio.flow.common.dcc_scripts.maya.gui.sanitychecker_gui as sanitychecker_ui


class MayaCheck(sc.BaseCheck):
    def select_nodes(self):
        cmds.select(self.nodes)


class CheckBKSN(MayaCheck):
    def __init__(self):
        name = 'Check BKSNs'
        categories = ['Setup']
        description = 'Verify that there are BKSN sets and that all the meshes in the BKSN has an unique name.'
        super(CheckBKSN, self).__init__(categories, name, description)
        self.check = True
        self.fix = False
        self.select = True
        self.emptysets = []

    def select_nodes(self):
        cmds.select(self.empty, noExpand=True)
        cmds.select(self.nodes, add=True)

    def run(self):
        self.nodes = []
        self.emptysets = []
        nothing = False
        selectionsets = cmds.ls('*_BKSN', type='objectSet') or []
        if not selectionsets:
            nothing = True
            self.logger('error', 'No BKSN found')
        for selectionset in selectionsets:
            set_elements = cmds.sets(selectionset, query=True)
            if not set_elements:
                self.logger('error', "The BKSN '{}' is empty".format(selectionset))
                self.emptysets = self.emptysets + selectionset
                continue
            shortnames = [i.split('|')[-1] for i in set_elements]
            duplicates = set([x for x in shortnames if shortnames.count(x) > 1])
            nodes = []
            for node in duplicates:
                nodes = nodes + [i for i in set_elements if i.endswith(node)]
                self.nodes = self.nodes + nodes
                self.logger('error', "The BKSN '{}' have different meshes with the same names: {}".format(selectionset, nodes))
        if nothing or self.emptysets or self.nodes:
            raise sc.ValidationError
        else:
            self.logger('success', 'The BKSNs are valid')


class CheckMainCtrlsHierarchy(MayaCheck):
    hierarchy = ['c_FLY', 'root_FLY', 'c_WALK', 'root_WALK', 'WORLD']
    def __init__(self):
        name = 'Check Main Controllers Hierarchy'
        categories = ['Setup']
        description = 'Verify that the main controllers are in the right order and their names are unique ({})'.format('|'.join(self.hierarchy[::-1]))
        super(CheckMainCtrlsHierarchy, self).__init__(categories, name, description)
        self.check = True
        self.fix = False
        self.select = True

    def failed(self):
        return cmds.ls(self.hierarchy)

    def run(self):
        # Check Hierarchy
        nodes = cmds.ls('*', type='transform', long=True)
        children = [i for i in nodes if i.endswith(self.hierarchy[0])]
        children = cmds.ls(children, long=True)
        # We traverse all the parents from the deepest controller. If a controller is not found abort.
        for child in children:
            result = {self.hierarchy[0]: child}
            for i, u in enumerate(self.hierarchy):
                parent = child.rsplit("|", 1)[0]
                if child.endswith(self.hierarchy[i]):
                    result[self.hierarchy[i]] = child
                    child = parent
                else:
                    break  # The hierarchy from that children is either malformed or inexistant
            else:
                self.logger('success', 'The main controllers of the rig are valid')
                break  # Stop the loop, all controllers have been found
        else:
            self.logger('error', 'The main controllers are malformed')
            raise sc.ValidationError

        # Check Names Uniqueness
        self.nodes = cmds.ls(self.hierarchy)
        if len(self.nodes) != len(self.hierarchy):
            self.logger('error', 'Some ctrls are not unique: ' + str(self.nodes))
            raise sc.ValidationError
        self.logger('success', 'The main controllers of the rig are valid')


def launch_ui(checks=[], category=''):
    from qtpy import QtWidgets
    mainwindow = mutils.get_main_window('Sanity Checks')
    if not checks:
        checks = [CheckBKSN(), CheckMainCtrlsHierarchy()]
    checker = sc.SanityChecker(checks)
    mainwindow = QtWidgets.QMainWindow()
    gui = sanitychecker_ui.SanityCheckerUI(checker, mainwindow)
    gui.set_category(category)
    return gui
