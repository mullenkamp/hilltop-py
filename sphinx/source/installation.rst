Installation
============
Install via pip::

  pip install hilltop-py

Or conda::

  conda install -c conda-forge hilltop-py

.. note::
  This documentation describes version |release|. A new version reaches PyPI first and conda-forge a little later, so use pip if conda gives you an older version.

Requirements
------------
hilltop-py needs Python 3.10 or later. pip and conda install the dependencies for you: `pandas <https://pandas.pydata.org/docs/>`_, `pydantic <https://docs.pydantic.dev>`_ (version 2 or later), and `requests <https://requests.readthedocs.io>`_. The Hilltop class and the web service functions need nothing else, and they work on any operating system.

The two legacy modules have extra requirements. The COM module only works on Windows. It needs Hilltop Manager and `pywin32 <https://github.com/mhammond/pywin32>`_. You must install pywin32 yourself. The native Python module needs the Hilltop.pyd file that comes with Hilltop, so it is likely to only work on Windows as well.
