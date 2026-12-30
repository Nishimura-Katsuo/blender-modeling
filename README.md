# Blender Modeling

A **GPT skill for Codex** that helps an agent build, edit, and inspect Blender models. It includes six editable character bases, a modeling guide, and Python tools for checking silhouettes, curvature, topology, lighting, and motion. [Claude needs a few setup changes](#using-claude).

## Choose a starting point

| [01 · Woman](assets/baselines/01-woman.blend) | [02 · Younger Woman](assets/baselines/02-younger-woman.blend) | [03 · Man](assets/baselines/03-man.blend) | [04 · Younger Man](assets/baselines/04-younger-man.blend) |
| :---: | :---: | :---: | :---: |
| ![Teal eyes and a tapered jaw](assets/previews/01-woman-face.png) | ![Open amber eyes and a slight smile](assets/previews/02-younger-woman-face.png) | ![Strong brows and a broad chin](assets/previews/03-man-face.png) | ![Blue eyes and a softer jaw](assets/previews/04-younger-man-face.png) |
| [Full figure · 1.72 m](assets/previews/01-woman-figure.png) | [Full figure · 1.64 m](assets/previews/02-younger-woman-figure.png) | [Full figure · 1.84 m](assets/previews/03-man-figure.png) | [Full figure · 1.76 m](assets/previews/04-younger-man-figure.png) |

| [05 · Realistic Man](assets/baselines/05-realistic-man.blend) | [06 · Realistic Woman](assets/baselines/06-realistic-woman.blend) |
| :---: | :---: |
| <img src="assets/previews/05-realistic-man-face.png" width="220" alt="Dark eyes, broad jaw and stubble"> | <img src="assets/previews/06-realistic-woman-face.png" width="220" alt="Grey hazel eyes and a tapered jaw"> |
| [Full figure · 1.82 m](assets/previews/05-realistic-man-figure.png) | [Full figure · 1.70 m](assets/previews/06-realistic-woman-figure.png) |

Choose by proportions, facial structure and expression. Each name opens a self-contained Blender 5.2 project. The figures have continuous skin, live subdivision, UVs, editing groups, separate garments and relightable materials. Heights are approximate. All six are static and unrigged. The timeline changes the view and lighting. Character motion needs a rig and deformation tests.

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

Open the copy with **Load UI** enabled. **Portrait** and **Full figure** share one editable character. Choose a scene and frame, then press **F12**. Frame 1 is front on all six.

| Bases | Renderer and saved layout | Other views | Text Editor notes |
| --- | --- | --- | --- |
| 01–04 · Anime | EEVEE and Freestyle, Material Preview with scene lights and world | 24 steps of 15°. Frame 4 is three-quarter, 7 profile and 13 back. | `00   Portrait guide` |
| 05–06 · Realistic | Cycles, Solid view for editing | 2 three-quarter, 3 profile, 4 rear turn, 5 back, 6 opposite three-quarter | `00   Studio notes` |

For an existing scene, use **File → Append → the chosen file → Collection** and select the numbered figure. Disable **Instance Collections** and **Reuse Data** for independent edits. Appending leaves your cameras, lights and render engine in place. Use the project's matching renderer for the supplied shading. To browse the thumbnails, add [assets/baselines](assets/baselines) as an Asset Library and open **Character bases → Portraits**.

### Adapt the figure

- **01–04.** If the irises look blank in Solid mode, use Material Preview. Move the face shading controls and ink falloff into a frame that follows the head before rigging.
- **05–06.** Preserve the `Skin` UV map for fine hair. Layout hides these curves for editing. Enable **Curves** in Object Type Visibility to inspect them. The studio reflector lights only the eyes. Adjust `Skin finish` and `Ocular tissue` for skin and eye color. Refit lashes and tear lines after a lid edit.
- **01, 02 and 06.** The body support key at 1 fits the top. For the underlying form, hide the top and hardware and set the key to 0. Carry shared edits through both shapes. Refit clothing after proportion changes.

## Editing hands

Use the body mesh's `Thumb.L`, `Index.L`, `Middle.L`, `Ring.L`, or `Little.L` group to select one complete digit. Choose `.R` for the other side. Each selection includes the nail and rim. For the plate alone, use `Nail Index.L` or the corresponding digit name.

On 02, `Nail beds.L` and `Nail beds feet.L` select the hand and foot separately. On 03, `Fingernails.L` includes the full plates while `Nail crowns.L` selects just their centers. On 04, `Finger webs.L` holds the shared controls between fingers. Blend larger changes toward the palm and check the web after subdivision.

### Check changes

First judge the pose against a reference at figure size. For a suspect finger, compare width, depth and bend through a turn. Run these optional Blender commands from the skill directory on a project copy. Replace `hero.blend` with its path.

```sh
blender -b --factory-startup --disable-autoexec hero.blend --python-exit-code 1 -P scripts/digit_sections.py -- --digit Thumb.R --digit Index.R --out sections.json
blender -b --factory-startup --disable-autoexec hero.blend --python-exit-code 1 -P scripts/groom_review.py -- --out hair.json
```

- [Digit sections](scripts/digit_sections.py) works on all six resting figures. It uses the digit and nail selections to estimate the axis, then measures closed cuts from tip toward palm in world Blender units. Open cuts at the web and ambiguous contours have no width or depth. Compare like landmarks and station spacing. For tight curls locate joints manually. The projected span is unsuitable for measuring a bent chain.
- [Fine hair](scripts/groom_review.py) applies to 05 and 06. UV anchors can translate without turning the shafts. Check the reported strand indices, direction, clearance and tip radius against the evaluated skin. Reorient or refit affected curves after a wrist or face edit. Sampling can miss contacts between points. The script assumes a closed, outward-facing surface and matching uniformly scaled hair and skin frames.

## Using Claude

This version targets GPT. To adapt it for Claude, put the skill in your Claude host's skill directory, replace the Codex invocation and install path in the examples, and point the agent to [AGENTS.md](AGENTS.md) through its project instructions. Claude can ignore `agents/openai.yaml`. Map any optional image or inspection tools to ones available in that host. Keep the same page reader, Python helpers, and Blender files.

See [AGENTS.md](AGENTS.md) for maintenance and validation, and the [source index](references/sources.md) for the techniques behind the guide.

## Licensing

The tools and code examples use [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). The character files, previews, and written guide use [CC BY 4.0](LICENSES/CC-BY-4.0.txt), which allows commercial reuse and adaptation with credit. See [licensing and sample credit](LICENSE.md) for the full breakdown. The underlying MakeHuman and MPFB assets in 05 and 06 retain [CC0](LICENSES/CC0-1.0.md). Linked sources keep their own terms.
