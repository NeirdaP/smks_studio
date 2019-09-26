from ..entities import _base_entities

from . import _base
from . import ctrl


class XX_Execute(_base.VrakCmd):

    def run(self, eid):
        entity = self.scene().get_entity(eid)

        self.build_all_entities()
        entity.execute(self.app)


class XX_GetExecutableIds(_base.VrakCmd):
    
    def run(self):
        import time
        start_t = time.time()

        self.app.session().stage().scene().build_all_entities()
        self._result = (
            sorted(self.scene()._entities[_base_entities.Executable].keys())
            +
            sorted(self.scene()._entities[_base_entities.Render].keys())
        )


class VrakCmds(_base.CmdCollection):

    def __init__(self, app):
        super(VrakCmds, self).__init__(app)
        self.add_cmds('ctrl', ctrl.CtrlCmds)
