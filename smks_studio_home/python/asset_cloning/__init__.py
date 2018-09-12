from file import SyncData
from window import Window

if __name__ == '__main__':
    import sys
    import logging

    from qtpy import QtWidgets

    logging.basicConfig(stream=sys.stdout, format="%(name)s - %(levelname)s: %(message)s")

    app = QtWidgets.QApplication(sys.argv)

    file_to_read = sys.argv[1]
    data = SyncData(file_to_read)

    if not data.files:
        data.files.add('P:\\DEV\\dev\\smks_studio\\log.txt')
        data.files.add('P:\\KABARET_PROJECTS\\TFOU\\WORK\\vraks\\default_lighting.vrak')
        data.files.add('P:\\KABARET_PROJECTS\\FruttiVeggi\\WORK\\edith\\FV01\\Delivery\\FV01_Delivery-comp.aep')
        data.files.add('P:\\KABARET_PROJECTS\\FruttiVeggi\\PROD\\RECEPTION\\'
                       '2018.03.27_CreationDossier&RassemblementElements\\Interfel_Univers Fraich Fantasy.pptx')
        data.files.add('P:\\KABARET_PROJECTS\\FruttiVeggi\\WORK\\vraks\\WORK=render_settings.vrak')
        data.files.add('P:\\KABARET_PROJECTS\\FruttiVeggi\\WORK\\banks\\Bank\\PROPS\\Bench\\shad_anim\\Bench_for_anim.ma')
        data.replacement['Bench'] = 'Benji'
        data.save(file_to_read)

    window = Window()
    window.set_data(data)
    window.resize(900, 700)

    window.show()

    exit(app.exec_())


