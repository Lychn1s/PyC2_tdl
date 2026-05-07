"""Primitives module - basic executable actions.

Each primitive is a thin wrapper over PrimitiveExecutor, one class per file:
- MoveTo          : velocity × duration team move (legacy)
- Wait            : passive wait
- TeamGoto        : drive a whole team to (x, y)
- FormationGoto   : drive an explicit member list to (x, y)
"""
from pyc2_tdl.primitives.move_to import MoveTo
from pyc2_tdl.primitives.wait import Wait
from pyc2_tdl.primitives.team_goto import TeamGoto
from pyc2_tdl.primitives.formation_goto import FormationGoto

__all__ = ["MoveTo", "Wait", "TeamGoto", "FormationGoto"]
