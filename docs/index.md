# How the plugin sets the location
<!-- agent-hint
covers: the data flow, the stored location block, the bus messages, the limits
source: ovos_phal_plugin_gpsd/__init__.py
generated: no
verify: (s=ovos_phal_plugin_gpsd/__init__.py; for k in $(sed -n '/^```json/,/^```/p' docs/index.md | grep -o '"[a-z_]*":' | tr -d '":' | sort -u); do grep -q "\"$k\"" $s || exit 1; done; n=$(grep -o 'data_points\[-[0-9]*:\]' $s | grep -o '[0-9][0-9]*'); grep -q "last $n fixes" docs/index.md && for t in $(grep -o '^| `configuration\.[a-z]*`' docs/index.md | cut -d'`' -f2); do grep -q "\"$t\"" $s || exit 1; done)
see: ../README.md
-->

The plugin turns the fixes of a GPS receiver into the location of the device. This page tells you what it stores and when. The plugin [does not load](../README.md#limit-the-plugin-does-not-load), so the text describes what the code does.

```mermaid
flowchart LR
    A[gpsd at 127.0.0.1:2947] -->|TPV records| B[mean of the last 15 fixes]
    B -->|the rounded position changes| C[timezone and city lookup]
    C --> D[user configuration]
    D --> E[bus messages]
```

## Position

A background thread reads the `gpsd` stream. It uses each `TPV` record that has a latitude, and keeps the mean of the last 15 fixes.

The plugin writes the location on the first fix. Then it writes the location again when the latitude or the longitude of the mean, rounded to `decimal_places`, changes. The stored coordinates are the mean without rounding.

## The location block

For a fix at 38.72225, -9.13934, the code builds this `location` block:

```json
{
  "coordinate": {"latitude": 38.72225, "longitude": -9.13934},
  "timezone": {"code": "Europe/Lisbon", "name": "Europe/Lisbon"},
  "city": {
    "code": "Lisbon",
    "name": "Lisbon",
    "state": {
      "code": "PT",
      "name": "Lisbon",
      "country": {"code": "PT", "name": "PT"}
    }
  }
}
```

The two lookups run on the device, with no network. [timezonefinder](https://github.com/jannikmi/timezonefinder) gives the timezone. [reverse_geocoder](https://github.com/thampiman/reverse-geocoder) gives the nearest place in its `rg_cities1000.csv` file.

| Value | Content |
| :--- | :--- |
| `city.name` | the name of the place |
| `city.code` | the second administrative level of the place |
| `city.state.name` | the first administrative level of the place |
| `city.state.code` and both `country` values | the two-letter country code |

The `timezone` block has no UTC offset. When a lookup raises an error, the plugin does not add that key, or keeps the value from the fix before.

## Bus messages

The plugin stores the block in the user configuration file and sends these messages.

| Message | Data |
| :--- | :--- |
| `configuration.updated` | none |
| `configuration.patch` | `config`: the full user configuration, with the `location` block |

## Limits

- The plugin replaces the `location` block of the user configuration. A location that you set by hand does not stay.
- When `gpsd` does not answer at start, the reader thread stops with `ConnectionRefusedError`. When `gpsd` closes the connection, the thread stops too. The plugin does not connect again. Start `gpsd`, then restart PHAL.
