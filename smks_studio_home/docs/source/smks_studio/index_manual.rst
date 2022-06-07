Smks Studio is the tool used to manage the dataflow and the workflow of Supamonks productions.
This tool is based on the Kabaret framework (https://www.kabaretstudio.com/home). Historically,
we call our tool Kabaret instead of Smks Studio, actually Smks Studio use the Kabaret GUI and load Productions data
with some flows which inherits kabaret.flow.Object. Within these flows, we find especially some **Organ** projects.
:py:class:`smks_studio.flow.organ.project.OrganProject` is the flow mostly used at Supamonks, it's based on Maya and
bring Assets from Modelisation to Rendering.

.. image:: /images/smks_studio_example.png
   :align: center

To run Smks Studio: `python -m smks_studio.gui.app`

.. toctree::
   :caption: Contents
   :maxdepth: 1

   kabaret_manual.rst
   prod_manual.rst
   flow/organ/.index.rst
   flow/eggo/.index.rst
   flow/burrow/.index.rst
   gui/.app.rst
