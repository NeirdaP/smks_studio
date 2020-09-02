from kabaret import flow

from smks_studio.flow.common.action.edit_action import TextEditorsAction

from . import ProductionWorkFile


class TextFile(ProductionWorkFile):

    edit = flow.Child(TextEditorsAction)
