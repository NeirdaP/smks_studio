"""
gui.py
===================================
main module which run SFR, use --help to know how to use the script
return 0 when replacements have been processed, 1 otherwise
.. codeauthor:: Steeve VINCENT (firegreen) <firegreen_dev@gmail.com>
"""


def get_args_parser():
    import argparse
    parser = argparse.ArgumentParser(
        prog='SFR',
        description="SFR UI:\n"
                     "usage:\n"
                     "\tsfr.gui <data_file>\n\n"
                     "\t<data_file>: File describing files to clone and expression to change before cloning, "
                     "use sfr.Descriptor class for creating this file"
    )
    parser.add_argument("descriptor", help='Path of the descriptor file')

    parser.add_argument(
        '-s', '--style', default='',
        help='Path of the css file or Python class path (styles.dark.DarkStyle)'
    )

    return parser


if __name__ == '__main__':
    import sys
    import os
    import logging
    import importlib

    if 'QT_API' in os.environ:
        del os.environ['QT_API']

    from qtpy import QtWidgets

    from .window import Window
    from .descriptor import Descriptor

    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logging.root.name = 'Asset Cloning'

    app = QtWidgets.QApplication(sys.argv)

    parser = get_args_parser()
    args = parser.parse_args(sys.argv[1:])
    file_to_read = args.descriptor

    data = Descriptor(file_to_read)

    if not data.files:
        logging.error("The file %r is invalid" % file_to_read)
        parser.print_help()
        exit(1)

    window = Window()
    window.set_data(data)
    window.resize(1000, 700)
    window.setWindowTitle("SFR")
    style_file = args.style
    if os.path.isfile(style_file):
        with open(style_file) as fs:
            window.setStyleSheet(fs.read())
    else:
        style_class = style_file.rsplit('.', 1)
        try:
            if len(style_class) <= 1:
                raise AttributeError("Invalid class")
            module = importlib.import_module(style_class[0])
            getattr(module, style_class[1])().apply(app)
            getattr(module, style_class[1])().apply(window)
        except (ImportError, AttributeError):
            logging.warning("Invalid style argument: %r" % style_class)

    window.show()

    try:
        exit(app.exec_())
    except RuntimeError:
        import traceback
        logging.error(traceback.format_exc())
