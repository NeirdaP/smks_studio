import sys
import getpass
from collections import OrderedDict

from qtpy import QtCore, QtWidgets

from kabaret import flow

from kabaret.app.session import KabaretSession

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses

from .gui import KawaWindow


class KawaSession(KabaretSession):

    def __init__(self, debug):
        super(KawaSession, self).__init__("KabaretWalker", debug=debug)
        self.app = QtWidgets.QApplication(sys.argv)
        self.win = KawaWindow(self)
        self.timer = QtCore.QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.tick)

    def dispatch_event(self, event_type, **data):
        if event_type == 'flow_touched':
            self.win.refresh(data['oid'])

    def exec_(self, args):
        self.win.show()
        self.win.set_oids(' '.join(args))
        self.timer.start()
        return self.app.exec_()

    @staticmethod
    def _get_content(session, oid):
        if not oid.startswith('/'):
            oid = '/' + oid
        params_list = OrderedDict()  # dict of object_oid: dict of param_oid: (name, ui_config, child_oid, value)
        try:
            relations, mapped_names = session.cmds.Flow.ls(oid)
        except flow.MissingRelationError:
            return params_list
        relations = sorted(relations, key=lambda x: x[0])
        params = []
        for (relation_name, relation_type, is_action, is_map, ui_config) in relations:
            if relation_type == 'Param' or relation_type == 'Child':
                child_oid = '/'.join((oid, relation_name))
                if 'Child' in relation_type:
                    ui_config['editor_type'] = 'goto'
                    value = child_oid
                else:
                    value = session.cmds.Flow.get_value(child_oid)
                params.append((
                    ui_config.get('label') or relation_name,
                    ui_config,
                    child_oid,
                    value
                ))
        params_list[oid] = params
        for name in mapped_names:
            child_oid = '/'.join((oid, name))
            params_list.update(KawaSession._get_content(session, child_oid))
        return params_list

    @staticmethod
    def _resolve_content(session, oids):
        results = OrderedDict()
        oids_list = oids.split(' ')
        for oid in oids_list:
            params_list = OrderedDict()  # dict of object_oid: dict of param_oid: (name, ui_config, child_oid, value)
            oid_parts = [oid_part.strip() for oid_part in oid.split('*')]
            resolved_oids = ['']
            for oid_part in oid_parts[:-1]:
                new_oids = []
                if oid_part.startswith('/'):
                    oid_part = oid_part[1:]
                for resolved_oid in resolved_oids:
                    new_oid = resolved_oid + '/' + oid_part
                    if new_oid.endswith('/'):
                        try:
                            relations, mapped_names = session.cmds.Flow.ls(new_oid[:-1])
                        except flow.MissingRelationError:
                            continue
                        for (relation_name, relation_type, is_action, is_map, ui_config) in relations:
                            if relation_type == 'Child':
                                new_oids.append(new_oid + relation_name)
                        for mapped_name in mapped_names:
                            new_oids.append(new_oid + mapped_name)
                    else:
                        new_oids.append(new_oid)
                resolved_oids = new_oids

            oid_part = oid_parts[-1].strip('/')
            resolved_oids = [ resolved_oid + '/' + oid_part for resolved_oid in resolved_oids ]

            for resolved_oid in resolved_oids:
                params_list.update(KawaSession._get_content(session, resolved_oid.strip('/')))
            results[oid] = params_list
        return results

    def get_content(self, oid):
        return self._get_content(self, oid)

    def resolve_content(self, oids):
        return self._resolve_content(self, oids)


if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args which is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args \
        = KawaSession.parse_command_line_args(argv)
    session = KawaSession(debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    return_code = session.exec_(remaining_args)
    session.close()
    exit(return_code)
