hilltop-py - Hilltop Python tools
==================================
This package contains a variety of Python tools for accessing data contained in `Hilltop <http://www.hilltop.co.nz/>`_.

The **Hilltop class** is the recommended way to use the package. It is built on the functions of the web_service module. These functions can also be called directly. The older COM and native Python modules are still included, but they are no longer maintained.

Try it out and provide feedback on the `GitHub page <https://github.com/mullenkamp/hilltop-py>`_ to improve the package!

Any measurement that a Hilltop server lists can be requested, whatever its Data Type. The HydSection and HydFacecard types are the two exceptions. They have not been implemented. Servers normally list these two without any measurements, so there is nothing to request. If you find a server that does provide measurements for them, please open an issue on GitHub.

.. note::
  The web service functions were rewritten for version 2, and their terminology now follows Hilltop's more closely. Consequently, scripts written for version 1 need some changes.

For further information about the Hilltop server, please look through the `official Hilltop server doc <https://github.com/mullenkamp/hilltop-py/raw/master/sphinx/source/docs/Hilltop_Server_Manual.doc>`_.

The GitHub repository is found `here <https://github.com/mullenkamp/hilltop-py>`_.

.. toctree::
   :maxdepth: 2
   :caption: Sections

   installation
   usage
   package_references
   license-terms
