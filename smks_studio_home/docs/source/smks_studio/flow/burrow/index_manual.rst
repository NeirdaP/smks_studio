Burrow is the new Workflow used at Supamonks. This flow was built for RR and based
on the DPA Pipeline (https://vimeo.com/176475340) reflection. Everything is a task
and should generate different products which are different representation of the task.
For example, Lookdev has two main representation, an alembic cache for the meshes and
a blender scene for the lighting. These products can be consumed in other tasks whatever
they are, we can also has cycle between two tasks.


.. image:: /images/burrow.jpg
   :align: center

.. image:: /images/burrow2.png
   :align: center

.. image:: /images/kabaret_burrow.png
   :align: center


.. toctree::
   :caption: Contents
   :maxdepth: 1

   project/asset/.index.rst
   film.rst
