import os
from smks_studio.utils.file import is_image


SUPA_LOGO = r"L:\IMAGESBANK\_SUPA_LOGO\SUPAMONKS-PICTO_whitesmall.png"


def default_progress_visitor(message, progress):
    print(message, "%s%%" % (progress*100))


def resize_images_from_folder(source_path, destination_path, new_resolution, progress_vistor=None):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """
    from PIL import Image, ImageDraw, ImageFont

    if not progress_vistor:
        progress_vistor = default_progress_visitor

    # Creation des dossiers destinations
    if not os.path.exists(destination_path):
        try:
            os.makedirs(destination_path)
        except Exception as e:  # get Exception or OSError
            raise

    # -------------------------------------------------------------------------------------------------------------------------------------#
    elements = os.listdir(source_path)
    files_count = float(len(elements))
    for i, src_file in enumerate(elements):
        full_path = os.path.join(source_path, src_file)
        if is_image(full_path):
            img = Image.open(full_path)
            dst_file = os.path.join(destination_path, src_file)
            img.resize((new_resolution, new_resolution)).save(dst_file)
            progress_vistor("Resize %s into %sx%s -> %s" % (src_file, new_resolution, new_resolution, dst_file),
                            float(i)/files_count)


def reduce_images_from_folder(source_path, destination_path, new_resolution, progress_vistor=None):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """
    import shutil
    from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

    if not progress_vistor:
        progress_vistor = default_progress_visitor

    # Creation des dossiers destinations
    if not os.path.exists(destination_path):
        try:
            os.makedirs(destination_path)
        except Exception as e:  # get Exception or OSError
            raise

    # -------------------------------------------------------------------------------------------------------------------------------------#
    elements = os.listdir(source_path)
    files_count = float(len(elements))
    for i, src_file in enumerate(elements):
        full_path = os.path.join(source_path, src_file)
        if os.path.isfile(full_path) and is_image(full_path):
            try:
                img = Image.open(full_path)
            except UnidentifiedImageError:
                continue
            dst_file = os.path.join(destination_path, src_file)
            if new_resolution < img.width:
                img = img.resize((new_resolution, new_resolution), resample=Image.NEAREST)
                progress_vistor("Resize %s into %sx%s -> %s" % (src_file, new_resolution, new_resolution, dst_file),
                                float(i) / files_count)
            else:
                progress_vistor("%s is smaller than %sx%s, save as it" % (src_file, new_resolution, new_resolution),
                                float(i) / files_count)
            try:
                img.save(dst_file)
            except Exception as e:
                progress_vistor("Cannot save %s due to %s" % (dst_file, e),
                                float(i) / files_count)
                shutil.copyfile(full_path, dst_file)
                try:
                    img.save(dst_file, compression='tiff_jpeg')
                except Exception as e2:
                    progress_vistor("Cannot save %s due to %s" % (dst_file, e2),
                                    float(i) / files_count)



def burn_text_blender_rendered(path, dest, alignX="right", alignY="top", sizeFont=12, logo_size=(0.1, 0.1),
                                date=True, host_name=True, file_path=True, frame=True, frame_range=True,
                                scene_name=False, camera=True, lens=True, time_code=True, render_time=True,
                                memory_ram=True, extra_metadata=True, extra=None):
    """
    ADD METADATA INFORMATION INTO IMAGE RENDER FROM BLENDER
    .. codeauthor:: Meddy Boy <https://gitlab.com/meddyboy>

    Change log:
        Display metadata information from Blender rendering, check the "True" or "False" elements to display or not the element on the rendered image.
        extraMetadataUser ="" --> put the key to identify the User
        extraMetadataVersion ="" --> put the key to identify the Version and put TRUE --> chkExtraMetadata = True

        #Position of Information Table in Percent
        posX = 9 --> % image x position
        posY = 14 --> % image y position

            #Key to Add
            extraMetadataUser = "" #Key to Add here to looking for User
            extraMetadataVersion = "" #Key to Add here to looking for Version

       -----------------------------------Customize Displaying Informations--------------------------------
        chkDate = True #Date and Time Render
        chkHostName = True #Hostname of machine Render
        chkFile = True #Name File Blender
        chkFrame = True #Current Frame of Render
        chkFrameRange = True #Range Frame of Render
        chkScene = False #Scene Name
        chkSeparate = True #-----------------------
        chkCamera = True #Name of Camera
        chkLens = True #Name of Camera Render
        chkTimeCode = True #Timecode
        chkRenderTime = True #Render Time
        chkMemoryRam = True #Memory Ram

    chkLogo = True #Supamonks Logo
    chkExtraMetadata = True #ExtraMetadata
    Example to use
    path = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\test\\burn_out"
    dest = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\test\\burn_out\\out"
    LogoSupaMonks = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\logoSupamonk.jpg"
    BurnText(path,dest,chkLogo = False,chkExtraMetadata = False)
    -->No Displaying logo and Desactivate ExtraData

    BurnText(path,dest,chkLogo = False,chkExtraMetadata = False)
    -->No Displaying logo and Desactivate ExtraData

    """
    import logging
    from qtpy import QtGui, QtCore

    logger = logging.getLogger("kabaret.smks_studio.images")
    logger.info("Burning metadata\nprogress:0")
    max = len(os.listdir(path))
    for i, image_basename in enumerate(os.listdir(path)):
        logger.info("Burning metadata\nprogress:%s" % (100*i/max))
        if is_image(image_basename):
            info = []
            image_path = os.path.join(path, image_basename)
            image = QtGui.QImage(image_path)
            data = dict((key, image.text(key)) for key in image.textKeys())
            if date:
                info.append('Date: ' + data.get("Date", "unknown"))
            if host_name:
                info.append('Hostname: ' + data.get("Hostname", "unknown"))
            if file_path:
                info.append('File: ' + os.path.basename(data.get("File", "unknown")))
            if scene_name:
                info.append('Scene: ' + data.get("Scene", "unknown"))
            if time_code:
                info.append('Time: ' + data.get("Time", "unknown"))
            if frame_range:
                info.append('FrameRange: ' + data.get("FrameRange", "unknown"))
            if frame:
                info.append('Frame: ' + data.get("Frame", "unknown"))
            if camera:
                info.append('Camera: ' + data.get("Camera", "unknown"))
            if lens:
                info.append('Lens: ' + data.get("Lens", "unknown"))
            if render_time:
                info.append('RenderTime: ' + data.get("RenderTime", "unknown"))
            if memory_ram:
                info.append('Memory: ' + data.get("Memory", "unknown"))

            if extra:
                for key, value in extra.items():
                    info.append('%s: %s' % (key, value))
            burn_text(image, '\n'.join(info), os.path.join(dest, image_basename), size_font=sizeFont,
                      align_x=alignX, align_y=alignY, supa_logo_size=logo_size)
    logger.info("Burning metadata\nprogress:100")


def burn_text(src_path, text, dst_path, bottom_text='' ,font="verdana", size_font=12, align_x="left", align_y="top",
              margin_x=10, margin_y=10, supa_logo_size=(0.1, 0.1)):

    from qtpy import QtWidgets, QtGui, QtCore

    # get a font
    font = QtGui.QFont(font, size_font, QtGui.QFont.Bold)
    p = QtGui.QPainter()
    image = QtGui.QImage(src_path)
    p.begin(image)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(QtGui.QPen(QtCore.Qt.white))
    p.setFont(font)

    '''Create Rectangle'''
    size = image.size()
    width = size.width()
    height = size.height()
    metrics = QtGui.QFontMetrics(font)
    text_w = metrics.size(QtCore.Qt.TextWordWrap, text).width()
    text_h = QtGui.QFontMetrics(font).height() * len(text.split('\n'))

    '''Fill color black'''
    p.setBrush(QtGui.QColor(0, 0, 0, 128))
    p.drawRect(QtCore.QRect(width - text_w - margin_x*2, 0,
                            text_w + margin_x*2, text_h + margin_y * 2))

    # Make text info
    p.drawText(image.rect().adjusted(margin_x, margin_x, -margin_y, -margin_y), QtCore.Qt.AlignRight, text)

    # put Text in the imageBase
    #d.text((10, 10), text, (255, 255, 255), font=font)


    # Add Supamonks Logo
    if sum(supa_logo_size) > 0.001:
        # LOGO SUPAMONKS
        logo = QtGui.QImage(SUPA_LOGO)
        size = [int(supa_logo_size[0] * image.width()), int(supa_logo_size[1] * image.height())]
        size[1] = int(size[0] * logo.height() / logo.width())
        logo_scaled = logo.scaled(size[0], size[1], QtCore.Qt.KeepAspectRatio)
        p.drawImage(0, 0, logo_scaled)

    # Verifing the folder destination existing
    if not os.path.isfile(dst_path):
        os.mkdir(os.path.dirname(dst_path))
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


