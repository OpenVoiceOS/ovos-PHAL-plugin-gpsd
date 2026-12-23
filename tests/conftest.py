"""ovos-config reads its paths at import, and the plugin writes a config file."""
import os
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
