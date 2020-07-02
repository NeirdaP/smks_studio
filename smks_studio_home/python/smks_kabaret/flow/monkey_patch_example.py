from kabaret import flow

from smks_studio.flow.organ.project.film.lighting import Lighting

global self


# Monkey patch of smks_studio.flow.organ.project.film.shot.Shot
class CustomLighting(Lighting):
    def hook_init_lighting(self):
        print("Yolo World %r" % self.name())


self.set_relation("lighting", flow.Child(CustomLighting))


# Monkey patch of smks_studio.flow.organ.project.film.lighting.Lighting
def my_hook(self):
    print("Yolo World %r" % self.name())


self.set_method("hook_init_lighting", my_hook)


def hook_maya_load(self):
    print("Loading of %r " % self.oid())


self.set_method("on_maya_load", hook_maya_load)
