def find_action(actions, name):
    action = [action for action in actions if name in action.text().lower().replace('&', '')]
    if action:
        return action[0]
    return None


def change_workspace(name):
    app = Krita.instance()

    workspaces = app.action('window')
    workspace_action = find_action(workspaces.menu().actions(), 'workspaces')
    if not workspace_action:
        return
    anim_workspace_action = find_action(workspace_action.menu().actions(), name)
    if not anim_workspace_action:
        return
    anim_workspace_action.trigger()


img_ext = ['.png', '.jpeg', '.jpg', '.bmp', '.exr', 'gif']
def is_image(file):
    return any(file.endswith(ext) for ext in img_ext)


def main(args):
    import os
    import json

    from PyQt5.QtWidgets import QMessageBox, QWidget
    from PyQt5.QtGui import QImageReader
    from PyQt5.QtCore import QSize
    import krita

    global Krita

    class InitDocument(krita.Extension):

        def __init__(self, parent):
            krita.Extension.__init__(self, parent)
            pass

        def setup(self):
            pass

        def createActions(self, window):
            app = Krita.instance()
            document_path = args[0]
            if not document_path.endswith('.kra'):
                document_path = document_path + '.kra'

            inputs = args[1]
            settings = args[2]
            rez = QSize(settings.get('width', 256), settings.get('height', 256))
            animations = []
            image_inputs = []
            for input in inputs:
                if os.path.isdir(input):
                    basename = os.path.basename(input)
                    files = [os.path.join(input, filename) for filename in os.listdir(input)]
                    files = sorted(file for file in files if os.path.isfile(file) and is_image(file))
                    if not files:
                        continue
                    image_data = QImageReader(files[0])
                    animations.append(files)
                elif is_image(input):
                    image_inputs.append(input)
                    image_data = QImageReader(input)
                size = image_data.size()
                rez.setWidth(max(size.width(), rez.width()))
                rez.setHeight(max(size.height(), rez.height()))

            document = app.createDocument(rez.width(), rez.height(), basename,
                                          settings.get('color_model', 'RGBA'), 'U8', '', 300)
            document.setFramesPerSecond(settings.get('fps', 25))
            for animation in animations:
                document.importAnimation(animation, 0, 1)
            for image_input in image_inputs:
                document.createFileLayer(image_input, 0, 1)
            app.activeWindow().addView(document)
            root = document.rootNode()
            retake = document.createNode("work", "paintLayer")
            root.addChildNode(retake, None)
            change_workspace('animation')
            document.setFileName(document_path)
            document.save()

    Krita.instance().addExtension(InitDocument(Krita.instance()))
