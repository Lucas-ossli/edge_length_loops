# Edge Length Loops

Blender add-on that sets the length of all edges connecting two loops at once.

Made for Blender 5.2 LTS or newer.

## Installation

1. On this page, click **Code > Download ZIP**.
2. In Blender, open **Edit > Preferences > Get Extensions**, click the arrow in the top right corner and choose **Install from Disk**.
3. Select the downloaded ZIP file.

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
