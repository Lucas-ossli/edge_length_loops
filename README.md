# Edge Length Loops

Blender add-on that sets the length of all edges connecting two loops at once.

Made for Blender 5.2 LTS or newer.

## Installation

Add this repository to Blender once, and new versions show up as updates:

1. If you installed the add-on from a ZIP file before, uninstall it first.
2. In Blender, open **Edit > Preferences > Get Extensions > Repositories**, click **+** and choose **Add Remote Repository**.
3. Paste this URL and confirm:

   ```
   https://raw.githubusercontent.com/Lucas-ossli/edge_length_loops/extensions/index.json
   ```

4. Search for **Edge Length Loops** in **Get Extensions** and click **Install**.

When a new version is out, click **Update** in **Get Extensions**. Turn on **Check for Updates on Startup** in the repository settings to be notified.

## Releasing a new version

Raise `version` in `blender_manifest.toml` and push to `main`. GitHub Actions tests the add-on and publishes it. Pushes that keep the same version are tested but not published.

## Usage

The panel is in **N > Edit > Edge Length Loops**, in Edit Mode.

1. Select the top loop and click **Set Start**. This loop never moves.
2. Select the bottom loop, choose the **Length** and the direction, and click **Apply Length**.

Both loops need the same number of vertices and must be connected by direct edges.

### Direction

| Option | What it does |
| --- | --- |
| Automatic | Straight, parallel edges, perpendicular to the start loop |
| Follow Edges | Each vertex keeps the direction its edge already has, preserving the slant |
| Angle | Edges tilted by the chosen angle, rotating around each start vertex. 0° is straight. Positive tilts towards the positive side of the axis along the loop (for example, +X); closed loops open outwards |
| X, Y, Z | Straight edges along the chosen global axis |

### Measure

Shown when the object scale is not 1.

- **Local**: same as Blender's Edge Length with N > Item set to Local.
- **Global**: actual size in the scene.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
