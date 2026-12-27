"""Collect python-docx's templates, and a real ``docx/parts`` folder beside them.

python-docx opens its default styles, settings, comments, header and footer as
``docx/parts/../templates/…``. In the app its modules live in an archive, so
``docx/parts`` did not exist and macOS could not walk through it: a Word file
without styles of its own failed to open.
"""

from pathlib import Path

import docx
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("docx")
datas += [(str(Path(docx.__file__).parent / "parts" / "__init__.py"), "docx/parts")]
