# Working on Blender Modeling

This repository is one installable **GPT skill for Codex**. Keep [SKILL.md](SKILL.md) at the root. [README.md](README.md) is the human quick start. Keep the examples in sync with the actual scripts.

## Using the skill

- For Blender work, run `python -B scripts/read_guide.py` from the skill root. Read one complete page per tool response and follow each footer in order. Restart if the guide changes or earlier pages leave context. Apply the relevant parts to the brief.
- Work on a project copy outside [assets/baselines](assets/baselines). For a new compatible character, use [baselines.py](scripts/baselines.py) to start from the closest body and face. Follow an explicit choice, a supplied mesh, or a request to build from scratch.
- Use regular Python for the guide reader and starter copy. Run helpers that import `bpy` in Blender. Resolve paths from the installed skill and project. Keep generated work, tests, and logs outside the skill.

## Adapting for Claude

Claude needs small host-specific changes. Point Claude's project instructions (for example, `CLAUDE.md`) to this file and the skill entry point. Adapt the skill location, invocation, shell, and optional image tools to that host. Omit the Codex UI metadata in `agents/openai.yaml` if unused. Retain the ordered reader and its context checks. The Blender assets and Python scripts are shared. Test discovery and a fresh project in the target host before claiming compatibility.

## Maintaining the skill

Keep routing and decisions in the guide, repeatable operations in [scripts](scripts), and research links in [references](references). Preserve the guide's unique closing marker. After editing, verify the page boundaries, examples, and links.

Follow the [license split](LICENSE.md) for code, documentation, and assets. Credit techniques in the [source index](references/sources.md). Before including third-party material, verify redistribution rights and compatibility, preserve required notices, and identify any exceptions by file.

Run the affected `check_*.py` scripts in separate background processes. This command tests the character library.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/check_baselines.py
```

When replacing a base, preserve its number, collection, catalog, and the shared character in both scenes. Update its preview and tests together. Reopen a copy with scripts disabled. Check the saved portrait and full figure against the approved renders, then append twice and verify independent edits. Recheck changed forms with the guide's geometry and lighting passes. Keep the EEVEE orbit on 01–04 and Cycles camera switches on 05–06. Test digit selections and nail borders in both families. For 05–06 preserve fine hair bindings and the eye reflector’s light link. After support edits check the evaluated strands, including the tips.

Before publishing, review the exact staged files and commit identity. Inspect decompressed Blender data, including unused string bytes, file-browser history, weak library paths, text blocks, and custom properties. Check image metadata for paths and identifying information. Keep private source art, local configuration, credentials, backups, and unrelated project history out of the repository.
