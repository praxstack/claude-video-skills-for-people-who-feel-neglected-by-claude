# Contributing

Bug reports and pull requests are welcome.

## Report a bug

Open an issue and include:

- the skill you used and the request you gave it,
- the output of `python3 <skill>/scripts/vstate.py status` in the film's project folder,
- the `NOTES.md` from `deliver/` if the film got that far, and your OS, Python, Node and ffmpeg versions.

## Change something

1. Edit `shared/` when the change is in the shared pipeline or references. `shared/` is the source of truth; each
   skill carries a copy. Run `python3 tools/sync_shared.py` afterwards.
2. Run the checks that CI runs:

   ```sh
   python3 -m pip install "pyyaml==6.0.2" "numpy==2.2.6" "soundfile==0.14.0" "opencv-python-headless==4.10.0.84"
   python3 tools/sync_shared.py --check
   python3 -m py_compile shared/scripts/*.py tools/*.py audit/*.py
   for f in shared/scripts/*.mjs skills/*/scripts/*.mjs; do node --check "$f"; done
   python3 tools/selftest.py
   python3 tools/test_research.py
   python3 tools/build_dist.py
   ```

   The tests also need `ffmpeg` on your PATH.
3. Open a pull request. Say what it changes and how you tested it. A fix for a film defect should add its lesson to
   [lessons-learned.md](shared/references/lessons-learned.md) and a regression test to `tools/selftest.py`.

To add a new animation tool, follow [tools/AGENT_BRIEF.md](tools/AGENT_BRIEF.md) and start from
[tools/SKILL_TEMPLATE.md](tools/SKILL_TEMPLATE.md).

To add a sample film, run `git lfs install` first. See [films/README.md](films/README.md).

## License

By contributing you agree that your work is released under the [MIT license](LICENSE).
