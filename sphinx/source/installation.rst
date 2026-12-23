Installation
============
Install via pip::

  pip install hilltop-py

Or conda::

  conda install -c conda-forge hilltop-py

.. note::
  The conda package can be several versions behind the one on PyPI. This documentation describes version |release|, so use pip if conda gives you an older version.

Requirements
------------
hilltop-py needs Python 3.10 or later. The main dependencies are `pandas <https://pandas.pydata.org/docs/>`_, `pydantic <https://docs.pydantic.dev>`_ (version 2 or later), and `requests <https://docs.python-requests.org>`_. `pywin32 <https://github.com/mhammond/pywin32>`_ is a dependency if the user wishes to use the COM module, but it is not installed by default. pywin32 is only for a Windows OS, so the COM module requires the user to be running a Windows OS. This is also likely the case for the native python module.
