# ovos-PHAL-plugin-gpsd

PHAL plugin that reads a `gpsd` stream and writes the device location to the OpenVoiceOS assistant configuration (`runtime.conf`).

## Map

| Path | Content |
| :--- | :--- |
| `ovos_phal_plugin_gpsd/__init__.py` | `GPSDPlugin` (lookups, configuration write, bus messages) and `GPSDaemon` (stream reader) |
| `ovos_phal_plugin_gpsd/version.py` | written by the release workflow; do not edit |
| `pyproject.toml` | dependencies and the `opm.phal` entry point `ovos-phal-plugin-gpsd` |
| `docs/index.md` | data flow, stored values, limits |
| `.github/workflows/` | shared workflows from `OpenVoiceOS/gh-automations` |

## Setup

```bash
uv venv -p 3.11
uv pip install --python .venv/bin/python --prerelease=allow -e '.[test]'
```

## Tests

Run `.venv/bin/python -m pytest tests`. The tests use a stand-in for `gpsd` (`tests/fake_gpsd.py`), so they need no receiver. A real run of the plugin needs a `gpsd` daemon at `127.0.0.1:2947`.

## Rules

- Open pull requests against `dev`, with conventional commit titles.
- Each agent hint in `README.md` and `docs/index.md` holds a `verify` command that compares the page with the code. Run it after you change a default, a key or a bus message.
