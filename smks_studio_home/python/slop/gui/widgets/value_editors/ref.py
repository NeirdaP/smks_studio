'''


'''

from ..value_editors.python_value import PythonValueEditor

from ....app.input import FormInput
from ..input_dialog import InputDialog

#from ....model.values import Ref

class RefValueEditor(PythonValueEditor):

    def _after_set(self):
        # todo: select using self._value
        
        inputs = FormInput('Select Item')
        inputs.add_field('Item', 'pick_item')
        inputs.add_button('Cancel', 0)
        inputs.add_button('Ok', 1)
        dialog = InputDialog(self._app, self.parentWidget(), inputs)
        dialog.exec_()
        inputs = dialog.get_inputs()
        dialog.deleteLater()
        if not inputs.get_result():
            print('NO RESULT' )
            return
        
        selected = inputs.get_value('Item')
        print('SELECTED', selected)
        
        self._set_value('@'+selected)

        