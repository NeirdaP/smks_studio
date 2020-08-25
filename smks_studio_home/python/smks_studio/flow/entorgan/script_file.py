import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.reversion_file import ReversionFile
from smks_studio.flow.common.action.edit_action import TextEditorsAction


class Example(flow.Object):

    content = flow.Param(
"""
# status.set(<'WAIT' | 'WIP' | 'OOP' | 'DONE' | 'ERR'>)

def run(worker, batch_item, destination_folder):
    print ("Hello Guy or Lady")
    print (worker, batch_item.item.get(), destination_folder)
    if batch_item.status != "DONE":
	    if batch_item.item.get().name() == "Shot02":
	        batch_item.progress.set(0)
	        batch_item.status.set("ERR")
	        batch_item.message.set("I don't like Shot02 so let's give up")
	    else:
	        batch_item.progress.set(100)
	        batch_item.status.set("DONE")
	        batch_item.message.set("Sounds good man")
    print ("Bye")
    # raise RuntimeError("An error occurred")
""").ui(editable=False, editor="textarea")

class PythonScript(ReversionFile):

    ICON = 'python'

    script_example = flow.Child(Example)
    edit = flow.Child(TextEditorsAction).ui(label='Open')

    def path_extension(self):
        return 'py'