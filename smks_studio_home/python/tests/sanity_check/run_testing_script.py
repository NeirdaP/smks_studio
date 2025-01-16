"""
    Launcher for sanity check test
"""
import os.path
from smks_studio.flow.common.dcc_scripts.maya.script_executor import run_script_with_mayapy
import script_test_sanity_check

MAYAPY = r"C:\Program Files\Autodesk\Maya2022\bin\mayapy.exe"
SCRIPT_TEST = script_test_sanity_check.__file__


if __name__ == '__main__':
    process = run_script_with_mayapy(MAYAPY, SCRIPT_TEST, [],
                                     working_directory=os.path.dirname(__file__))
    process.wait()
    print(process.stdout.read())
    print(process.stderr.read())

