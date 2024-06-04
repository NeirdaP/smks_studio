import getpass
import os

from smks_studio.flow.common.dcc_scripts.resolve.utils import install_resolve_api

module_cache = os.path.join('.script_caches', 'data')
win_id = "Script Editor"

bmd = install_resolve_api()
ui = fusion.UIManager

_loop_running = False
ui_dispatcher = bmd.UIDispatcher(ui)

window = {
    'ID': win_id,
    'WindowTitle': win_id,
    1: ui.VGroup({
        'ID': "root",
        1: ui.HGroup({
            'Weight': 1,
            1: ui.TextEdit({
                'ID': 'Script',
                'TabStopWidth': 28,
                'LineWrapMode': 'NoWrap',
                'AcceptRichText': False,
                'Lexer': 'python',
            }),
        }),
        2: ui.HGroup({
            'Weight': 0,
            1: ui.Button({'ID': "Open", 'Text': "Open"}),
            2: ui.HGap(5),
            3: ui.Button({'ID': "Save", 'Text': "Save"}),
            4: ui.HGap(5),
            5: ui.Button({'ID': "Exec", 'Text': "Exec"}),
            6: ui.HGap(0, 2),
        }),
    })
}


def save_cache():
    try:
        os.makedirs(os.path.dirname(module_cache))
    except OSError:
        pass
    with open(module_cache + getpass.getuser().lower(), 'w') as fs:
        fs.write(window.Find('Script').PlainText)


def open_file(ev):
    file_to_open = fusion.RequestFile()
    if file_to_open:
        with open(file_to_open) as fs:
            window.Find('Script').PlainText = fs.read()
    save_cache()


def save_file(ev):
    file_to_save = fusion.RequestFile()
    if file_to_save:
        with open(file_to_save, 'w') as fs:
            fs.write(window.Find('Script').PlainText)
    save_cache()


def exec_script(ev):
    save_cache()
    script = window.Find('Script').PlainText
    print("EXEC:\n" + '-' * 20 + '\n%s\n' % script + '-' * 20)

    try:
        if '\n' in script:
            exec(script, globals(), locals())
        else:
            print(eval(script, globals(), locals()))
    except Exception:
        import traceback
        print("ERROR:\n" + '-' * 20 + '\n%s\n' % traceback.format_exc() + '-' * 20)


window = ui_dispatcher.AddWindow(window)

def on_close(*args):
    ui_dispatcher.ExitLoop()


window.On.Open.Clicked = open_file
window.On.Save.Clicked = save_file
window.On.Exec.Clicked = exec_script
window.On[window.ID].Close = on_close

try:
    with open(module_cache + getpass.getuser().lower()) as fs:
        window.Find('Script').PlainText = fs.read()
except (OSError, IOError):
    pass

print(
    "AVAILABLE VARIABLE:\n" + '-' * 20 + '\n%s\n' % '\n'.join(
        "%s: %s" % (key, value) for (key, value) in locals().items()
    ) + '-' * 20
)

window.Show()
ui_dispatcher.RunLoop()
