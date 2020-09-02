def find_action(actions, name):
    action = [action for action in actions if name in action.text().lower().replace('&', '')]
    if action:
        return action[0]
    return None


def change_workspace(name):
    app = Krita.instance()

    workspaces = app.action('window')
    workspace_action = find_action(workspaces.menu().actions(), 'workspace')
    if not workspace_action:
        workspace_action = find_action(workspaces.menu().actions(), 'espace')
        if not workspace_action:
            return
    anim_workspace_action = find_action(workspace_action.menu().actions(), name)
    if not anim_workspace_action:
        return
    anim_workspace_action.trigger()


img_ext = ['.png', '.jpeg', '.jpg', '.bmp', '.exr', 'gif']
def is_image(file):
    return any(file.endswith(ext) for ext in img_ext)


def is_krita_doc(file_path):
    import codecs
    first_line = []
    with codecs.open(file_path, encoding='latin-1') as fp:
        while 1:
            try:
                chars = fp.read(4)
            except UnicodeError:
                chars = '?'
            if not chars or '\n' in chars:
                break
            first_line.append(chars)
    return 'krita' in ''.join(first_line)


def main(smks_krita, args):
    import os

    try:
        from PyQt5.QtGui import QImageReader
        from PyQt5.QtCore import QSize
        import krita
    except ImportError as e:
        print("Krita Environment not available: %s" % e)
        return 1

    global Krita

    class InitDocument(krita.Extension):

        def __init__(self, parent, args):
            krita.Extension.__init__(self, parent)
            self._args = args

        def setup(self):
            pass

        def createActions(self, window):
            app = Krita.instance()
            document_path = self._args[0]
            change_workspace('anim')
            if os.path.isfile(document_path) and is_krita_doc(document_path):
                try:
                    document = app.openDocument(document_path)
                except:
                    pass
                else:
                    if document and len(document.topLevelNodes()) > 1:
                        window.addView(document)
                        return
            else:
                try:
                    os.makedirs(os.path.dirname(document_path))
                except OSError:
                    pass

            if not document_path.endswith('.kra'):
                document_path = document_path + '.kra'

            inputs = self._args[1]
            settings = self._args[2]
            rez = QSize(settings.get('width', 256), settings.get('height', 256))
            animations = []
            image_inputs = []
            basename = os.path.basename(document_path)
            for input in inputs:
                basename = os.path.basename(input)
                if os.path.isdir(input):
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
                                          settings.get('color_model', 'RGBA'), 'U16', '', 300)
            document.setFramesPerSecond(settings.get('fps', 25))
            max_animation_length = 10
            for animation in animations:
                max_animation_length = max(max_animation_length, len(animation))
                document.importAnimation(animation, 0, 1)
            document.setFullClipRangeEndTime(max_animation_length+1)
            for image_input in image_inputs:
                document.createFileLayer(image_input, 0, 1)
            root = document.rootNode()
            retake = document.createNode("work", "paintLayer")
            root.addChildNode(retake, None)
            document.setFileName(document_path)
            smks_krita.force_save()
            app.setBatchmode(False)
            window.addView(document)

    init_document_plug = InitDocument(Krita.instance(), args)
    Krita.instance().addExtension(init_document_plug)
