# ovos-PHAL-plugin-gpsd
<!-- agent-hint
covers: what the plugin does, the load failure, install and configuration
source: ovos_phal_plugin_gpsd/__init__.py, pyproject.toml
generated: no
verify: (c=$(grep -o 'get("decimal_places", [0-9]*' ovos_phal_plugin_gpsd/__init__.py | grep -o '[0-9]*$'); grep -q "\"decimal_places\": $c$" README.md && p=$(grep -o 'port=[0-9]*' ovos_phal_plugin_gpsd/__init__.py | cut -d= -f2) && grep -q "127.0.0.1:$p" README.md)
see: docs/index.md
-->

This [OpenVoiceOS](https://github.com/OpenVoiceOS) PHAL plugin reads the position from a `gpsd` daemon. It writes the coordinates, the timezone and the nearest city to the `location` block of the user configuration.

## Limit: the plugin does not load

The code imports `ovos_utils.configuration`, which `ovos-utils` does not have. PHAL logs the failure and continues without the plugin:

```text
$ python -c 'import ovos_phal_plugin_gpsd'
ModuleNotFoundError: No module named 'ovos_utils.configuration'
```

There is no configuration that avoids this failure. The other sections describe what the code does.

## Install

```bash
uv pip install --prerelease=allow ovos-phal-plugin-gpsd
```

The plugin needs:

- [ovos-PHAL](https://github.com/OpenVoiceOS/ovos-PHAL), which loads it
- a GPS receiver and a `gpsd` daemon on the same machine, at `127.0.0.1:2947`

## Configuration

PHAL loads each installed plugin, so the plugin needs no configuration block. To change a value, add this block to `mycroft.conf`:

```json
{
  "PHAL": {
    "ovos-phal-plugin-gpsd": {
      "decimal_places": 3
    }
  }
}
```

| Key | Default | Effect |
| :--- | :--- | :--- |
| `decimal_places` | `3` | the plugin writes the location again when the latitude or the longitude, rounded to this number of places, changes |
| `enabled` | `true` | `false` stops PHAL from loading the plugin |

The host and the port of `gpsd` are fixed.

## Documentation

| Page | What you get there |
| :--- | :--- |
| [How the plugin sets the location](docs/index.md) | the data flow, the stored values, the bus messages and the limits |

The [OpenVoiceOS technical manual](https://openvoiceos.github.io/ovos-technical-manual/) describes PHAL.

## License

[Apache-2.0](LICENSE).
