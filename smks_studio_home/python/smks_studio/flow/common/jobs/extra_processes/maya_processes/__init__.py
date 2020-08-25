from kabaret import flow

from .. import AvailableExtraProcesses, ExtraProcesses, ExtraProcess


class AvailableMayaExtraProcesses(AvailableExtraProcesses):
    _PROCESSES = dict()


class MayaExtraProcesses(ExtraProcesses):
    _available_processes = flow.Child(AvailableMayaExtraProcesses)

@AvailableMayaExtraProcesses.register_process
class HelloWorldProcess(ExtraProcess):

    def run(self, context):
        print("Hello World %r" % context)
