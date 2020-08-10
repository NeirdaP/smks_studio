Organ is the main Workflow used at Supamonks. This flow manage assets gathered in some banks and use this to
populate the shots of a production. Organ is mainly based on Maya and Vray Renderer.

Each asset is modelled and set up in Maya, then Organ make an Actor which will be used in Maya anim scenes which need it.

At the same time the surfacing of the asset is made with Vray and Vrak, Vrak is the tool which collect Vray
Materials and Settings data and reuse in others scenes.

When the animation is ready, Organ made a cache with Alembic (https://www.alembic.io/index.html) and cook
a new scene with animation cache, cloth and hairs and send it to the Lighting step. Rendering is managed
by Muster Dispatcher (https://www.vvertex.com/overview/) which run Vray Renderer in Maya processes. The
rendered images are picked in a Nuke script for the composition.

Finally, After Effects can be used to polish the final render.

.. image:: /images/organ.png
   :align: center

.. image:: /images/kabaret_organ1.png
   :align: center

.. image:: /images/kabaret_organ2.png
   :align: center


.. toctree::
   :caption: Contents
   :maxdepth: 1

   reversion_manual.rst
   project/bank/.index.rst
   project/bank/.asset.rst
   project/film/.index.rst
   project/film/.shot.rst
