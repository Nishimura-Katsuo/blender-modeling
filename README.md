# Blender Modeling

A **GPT skill for Codex** that helps an agent build, edit, and inspect Blender models. It includes four editable anime characters, a modeling guide, and Python tools for checking silhouettes, curvature, topology, lighting, and motion. [Claude needs a few setup changes](#using-claude).

## Choose a starting point

| [01 · Woman](assets/baselines/01-woman.blend) | [02 · Younger Woman](assets/baselines/02-younger-woman.blend) | [03 · Man](assets/baselines/03-man.blend) | [04 · Younger Man](assets/baselines/04-younger-man.blend) |
| :---: | :---: | :---: | :---: |
| ![Teal eyes and a tapered jaw](assets/previews/01-woman-face.png) | ![Open amber eyes and a slight smile](assets/previews/02-younger-woman-face.png) | ![Strong brows and a broad chin](assets/previews/03-man-face.png) | ![Blue eyes and a softer jaw](assets/previews/04-younger-man-face.png) |
| [Full figure · 1.72 m](assets/previews/01-woman-figure.png) | [Full figure · 1.64 m](assets/previews/02-younger-woman-figure.png) | [Full figure · 1.84 m](assets/previews/03-man-figure.png) | [Full figure · 1.76 m](assets/previews/04-younger-man-figure.png) |

Each name links to a self-contained Blender 5.2 file. The figures have different proportions and topology, live subdivision, UVs, editing groups, separate clothing, and relightable EEVEE materials. Heights are approximate. All four are bare-headed and unrigged.

## Install for GPT

Clone this repository or extract its ZIP into `~/.codex/skills/blender-modeling`. Put [SKILL.md](SKILL.md) directly inside that folder. Keep the [scripts](scripts), [assets](assets), [references](references), and [Codex metadata](agents/openai.yaml) together.

Give the agent access to Python 3 and Blender 5.2. Use the Blender executable's full path if `blender` is outside your PATH. Only the optional [sheet checker](scripts/sheet_check.py) needs Pillow and NumPy in your regular Python environment.

Try a request like this in a new Codex session.

> Use $blender-modeling to start from base 02. Match the face and proportions to my reference, keep the smile, and show me a three-quarter portrait and profile before adding the hairstyle.

## Start a project

From your **project directory**, use regular Python. These commands work in Bash and PowerShell with the installation path above.

```sh
python -B "$HOME/.codex/skills/blender-modeling/scripts/baselines.py" --list
python -B "$HOME/.codex/skills/blender-modeling/scripts/baselines.py" 02 --out hero.blend
```

The second command copies a complete studio and refuses to overwrite an existing file. You can also copy a single `.blend` by hand.

Open the copy with **Load UI** enabled. **Layout** frames the whole character in **Material Preview** with **Scene Lights** and **Scene World** on. If the irises look blank in Solid mode on bases 01, 02 or 04, switch back to Material Preview to see their shaders.

Switch between **Portrait** and **Full figure** and press **F12** for the camera render with ink. Both scenes share one character. Frames 1–24 orbit the camera and key in 15° steps. Frame 1 is front, 4 is three-quarter, and 7 is profile.

**For an existing scene**, use **File → Append → the chosen file → Collection** and select its numbered character. Disable **Instance Collections** and **Reuse Data** for independent edits. This brings in the figure alone. To browse the four thumbnails, add [assets/baselines](assets/baselines) as an Asset Library and open **Character bases → Portraits**.

Open **00   Portrait guide** in Blender's Text Editor for the body name, edit selections, and lighting controls. Before rigging, move the spatial face controls and ink falloff into a frame that follows the head. The orbit animates the studio. Character motion needs a rig and deformation tests.

## Editing hands

Use the body mesh's `Thumb.L`, `Index.L`, `Middle.L`, `Ring.L`, or `Little.L` group to select one complete digit. Choose `.R` for the other side. Each selection includes the nail and rim. For the plate alone, use `Nail Index.L` or the corresponding digit name. On 01 and 02, carry the same hand edits through both body shapes.

On 02, `Nail beds.L` and `Nail beds feet.L` select the hand and foot separately. On 03, `Fingernails.L` includes the full plates while `Nail crowns.L` selects just their centers. On 04, `Finger webs.L` holds the shared controls between fingers. Blend larger changes toward the palm and check the web after subdivision.

## Using Claude

This version targets GPT. To adapt it for Claude, put the skill in your Claude host's skill directory, replace the Codex invocation and install path in the examples, and point the agent to [AGENTS.md](AGENTS.md) through its project instructions. Claude can ignore `agents/openai.yaml`. Map any optional image or inspection tools to ones available in that host. Keep the same page reader, Python helpers, and Blender files.

See [AGENTS.md](AGENTS.md) for maintenance and validation, and the [source index](references/sources.md) for the techniques behind the guide.

## Licensing

The tools and code examples use [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). The character files, previews, and written guide use [CC BY 4.0](LICENSES/CC-BY-4.0.txt), which allows commercial reuse and adaptation with credit. See [licensing and sample credit](LICENSE.md) for the full breakdown. Linked sources keep their own terms.
