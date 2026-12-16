import os
import sys

# The tests describe the robots as they are written, wherever they run: on the laptop the robot's own service sets
# these (laptop/install.sh), and its updates run these tests, so they are cleared here first.
for _key in ("ROBOT_HOST", "ROBOT_BACKUP_DIR", "LOCAL_AI", "LOCAL_AI_URL", "LOCAL_AI_MODEL", "PP_UPDATE_BRANCH"):
    os.environ.pop(_key, None)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
