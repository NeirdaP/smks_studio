import os
from kabaret.app import resources
from smks_studio.utils.file import is_image


def default_progress_visitor(message, progress):
    print(message, "%s%%" % (progress*100))


def resize_images_from_folder(source_folder_path, destination_folder_path, new_resolution, progress_vistor=None):
    """
    Resize all images from a given folder into a destination with the given resolution by using
    OpenImageIO.
    :param source_folder_path: folder which contains images to resize
    :param destination_folder_path: destination folder
    :param new_resolution: destination resolution
    :param progress_vistor: visitor function
    :type new_resolution: int
    """
    import shutil
    import OpenImageIO as oiio

    if not progress_vistor:
        progress_vistor = default_progress_visitor

    # Creation of destination folder
    if not os.path.exists(destination_folder_path):
        try:
            os.makedirs(destination_folder_path)
        except FileExistsError as e:  # get Exception or OSError
            raise

    elements = os.listdir(source_folder_path)
    files_count = float(len(elements))
    for i, src_file in enumerate(elements):
        full_image_path = os.path.join(source_folder_path, src_file)
        if os.path.isfile(full_image_path) and is_image(full_image_path):
            destination_image_path = os.path.join(destination_folder_path, src_file)

            image_input = oiio.ImageInput.open(full_image_path)  # Needed to get channels info
            image_buf = oiio.ImageBuf(full_image_path)  # Needed to use ImageBufAlgo function

            image_info = image_input.spec()
            if new_resolution < image_info.width:
                # Specify all channels info into the new image spec info object
                resized_spec_info = oiio.ImageSpec(new_resolution, new_resolution, image_info.nchannels, oiio.UNKNOWN)
                resized_spec_info.channelformats = image_info.channelformats
                resized_spec_info.format = image_info.format
                resized_spec_info.channelnames = image_info.channelnames
                resized_image_buf = oiio.ImageBuf(resized_spec_info)

                oiio.ImageBufAlgo.resize(resized_image_buf, image_buf)
                oiio.ImageInput.close(image_input)
                progress_vistor("Resize %s into %sx%s -> %s" % (src_file, new_resolution, new_resolution,
                                                                destination_image_path),
                                float(i) / files_count)

                if not resized_image_buf.write(destination_image_path):
                    progress_vistor("Cannot save {}".format(destination_image_path),
                                    float(i) / files_count)
                    shutil.copyfile(full_image_path, destination_image_path)
            else:
                shutil.copyfile(full_image_path, destination_image_path)
                progress_vistor("%s is smaller than %sx%s, save as it" % (src_file, new_resolution, new_resolution),
                                float(i) / files_count)


def burn_text(src_path, text, dst_path, bottom_text='', font="verdana", size_font=12, align_x="left", align_y="top",
              margin_x=10, margin_y=10, supa_logo_size=(0.1, 0.1)):

    from qtpy import QtGui, QtCore

    # get a font
    font = QtGui.QFont(font, size_font, QtGui.QFont.Bold)
    p = QtGui.QPainter()
    image = QtGui.QImage(src_path)
    p.begin(image)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(QtGui.QPen(QtCore.Qt.white))

    p.setFont(font)

    '''Create Rectangle'''
    text_rect = image.rect().adjusted(margin_x*2, margin_x*2, -margin_y*2, -margin_y*2)
    background_rect = p.boundingRect(text_rect, QtCore.Qt.AlignRight | QtCore.Qt.TextWordWrap, text)
    background_rect = background_rect.adjusted(-margin_x*4, -margin_y*4, margin_x, margin_y)

    '''Fill color black'''
    p.setBrush(QtGui.QColor(0, 0, 0, 128))
    p.drawRect(background_rect)

    # Make text info
    p.drawText(text_rect, QtCore.Qt.AlignRight, text)

    # Add Supamonks Logo
    if sum(supa_logo_size) > 0.001:
        # LOGO SUPAMONKS
        logo = QtGui.QImage(resources.get("icons.flow", "supa_logo_small"))
        size = [int(supa_logo_size[0] * image.width()), int(supa_logo_size[1] * image.height())]
        size[1] = int(size[0] * logo.height() / logo.width())
        logo_scaled = logo.scaled(size[0], size[1], QtCore.Qt.KeepAspectRatio)
        p.drawImage(margin_x, margin_y, logo_scaled)

    # Verifing the folder destination existing
    parent_folder = os.path.dirname(dst_path)
    if not os.path.isdir(parent_folder):
        os.mkdir(parent_folder)
    image.save(dst_path)


def burn_text_maya_playblast(path, dest, host_name=True, file_path=True, date=True, frame=True, frame_range=True, start_frame=True, end_frame=True,
                             scene_name=False, camera=True, lens=True, time_code=True, render_time=True, sizeFont=12, logo_size=88):

    #from qtpy.QtWidgets import *
    #from qtpy.QtGui import *
    #from qtpy.QtCore import *
    import sys

    import logging
    logger = logging.getLogger("kabaret.smks_studio.images")
    logger.info("Burning info\nprogress:0")
    max = len(os.listdir(path))

    for i, image_basename in enumerate(os.listdir(path)):
        logger.info("Burning metadata\nprogress:%s" % (100*i/max))
        if is_image(image_basename):
            info = []
            image_path = os.path.join(path, image_basename)

            if date:
                date = 'Null'
            if host_name:
                hostname = 'Null'
            if file_path:
                file_name = 'Null'
            if scene_name:
                file_name = 'Null'
            if start_frame:
                start_frame = 'Null'
            if end_frame:
                end_frame = 'Null'
            if frame_range:
                range_frame = 'Null'
            if frame:
                frame_current = 'Null'
            if camera:
                camera_name = 'Null'
            if lens:
                lens_focale = 'Null'
            if render_time:
                render_time = 'Null'

    burn_result_top = frame_current +'\n'+start_frame+'\n'+ end_frame +'\n'+range_frame+'\n'+camera_name+'\n'+render_time+'\n'+lens_focale+'\n'
    burn_result_bottom = file_name + ' -  ' + date + ' -  ' + hostname

    '''get logo Supamonks'''
    logo = QImage(SUPA_LOGO)
    '''get image to process'''
    image = QImage(path)


    '''Begin process'''
    #layout = QHBoxLayout()
    p = QPainter()
    p.begin(image)
    p.setRenderHint(QPainter.Antialiasing)

    '''Contour Rectangle'''
    # col = QColor(0, 0, 0)
    # col.setNamedColor('#FFFFFF')
    # p.setPen(col)

    '''Get image size width and height'''
    size = image.size()
    width = size.width()
    height = size.height()

    '''Create Rectangle'''
    xLen = width / 6
    yLen = height / 5
    xPos = width - xLen
    yPos = 0
    rect1 = QRect(xPos - 1, yPos, xLen, yLen)
    rect_size = rect1.size()

    '''Fill color black'''
    p.setBrush(QColor(0, 0, 0, 128))
    p.drawRect(rect1)

    '''Create Rectangle2'''
    xLen = width
    yLen = 25
    xPos = 0.5
    yPos = height - yLen
    rect2 = QRect(xPos, yPos, xLen, yLen)
    rect_size = rect1.size()

    '''Fill color black2'''
    p.setBrush(QColor(0, 0, 0, 128))
    p.drawRect(rect2)

    '''Write text to burn bottom'''
    p.setPen(QPen(Qt.white))
    p.setFont(QFont("Times", sizeFont, QFont.Bold))
    p.drawText(image.rect(), Qt.AlignLeft | Qt.AlignBottom, burn_result_bottom)

    '''Draw the logo'''
    logo_scaled = logo.scaled(logo_size, logo_size, Qt.KeepAspectRatio)
    size_logo = logo_scaled.size()

    p.drawImage(0, 0, logo_scaled)

    '''Write text to burn'''
    p.setPen(QPen(Qt.white))
    p.setFont(QFont("Times", 12, QFont.Bold))
    p.text = burn_result_top
    p.drawText(image.rect(), Qt.AlignRight, p.text)

    '''Exit Painter'''
    p.end()
    #pixmap = QPixmap.fromImage(image)

    '''Save'''
    image.save(dest)

    logger.info("Burning info\nprogress:100")


