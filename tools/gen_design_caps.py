# -*- coding: utf-8 -*-
"""Write skip_design_caps_table.py: which Studio rows and choices each drawn design uses (see skip_design_caps).

Run after changing a design or what a Studio row does:  python tools/gen_design_caps.py
"""

import os
import pprint
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from tests.kodi_stubs import install_kodi_stubs  # noqa: E402

install_kodi_stubs()

import skip_design_caps  # noqa: E402
from tests.design_caps_addon import defaults_addon  # noqa: E402


def main():
    table = skip_design_caps.probe(defaults_addon())
    text = ('# -*- coding: utf-8 -*-\n"""Written by tools/gen_design_caps.py: do not edit (see skip_design_caps)."""\n\n'
            "TABLE = %s\n" % pprint.pformat(table, width=118, sort_dicts=True))
    with open(os.path.join(HERE, "skip_design_caps_table.py"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print("%d designs x sizes written" % len(table))


if __name__ == "__main__":
    main()
