# Lean Task development

Use the local lean-task skill for substantive work. Keep task databases,
credentials and machine-specific settings outside Git.

## Release tags

For every change to this project, including documentation and UI changes,
create a new version, publish the change to `main`, and create and push an annotated
`vX.Y` (or `vX.Y.Z`) tag for the release commit.

1. Bump `dashboard/lean_task_version.py` and update the Persian guide.
2. Run tests, then build `scripts/build-update.py VERSION` and
   `scripts/build-release.py VERSION`.
3. Commit the release files, including both `update-bundle` files, and push
   `main`. Respect an explicit user request to keep work local or defer publication.
4. Run `python3 scripts/tag-release.py --push` to verify and publish the tag.
   Never move or overwrite an existing release tag. Investigate conflicts.
