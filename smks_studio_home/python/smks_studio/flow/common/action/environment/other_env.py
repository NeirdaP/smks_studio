# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import sys
from smks_studio.flow.common.action.environment import CustomEnvironments


class GuerillaEnvironments(CustomEnvironments):

    def add(self, environment_name, environment_type=None):
        env = super(GuerillaEnvironments, self).add(environment_name, environment_type)

        self.executable.set(r"I:\bin\GuerillaRender\2.1.0b19_smks\guerilla.exe")

        env.environment_variables.set_key('PATH', r'$PATH;I:\bin\_TMP\Yeti\Yeti-v2.0.25_Maya2015\bin')
        env.environment_variables.set_key('RLM_License', '5053@SUPAFARM01')
        env.environment_variables.set_key('GUERILLA', os.path.dirname(self.executable.get()))
        env.environment_variables.set_key('GUERILLA_PYTHON_LIBRARY', r"I:\bin\Python273_KBR\python27.dll")
        samples = os.path.join(os.path.dirname(os.path.dirname(self.executable.get())), "samples")
        env.environment_variables.set_key('SAMPLES', samples.replace('\\', '/'))
        env.environment_variables.set_key('PYTHONHOME', os.path.dirname(sys.executable))
