# My flatpak's

This repo is a automatically updating flatpak repository for all of my projects.

Please submit pr's to add to the build sentence! scripts/dictionary.txt

## Requirements

To be built and listed by the system, an app needs:

- a Flatpak manifest in the repo (for example `ing.stab.AppRoller.yml`)
- at least one git tag (the build checks out the latest tag, atleast make a stable tag.)
- the manifest to build on both x86_64 and aarch64 inside the Flatter container
- AppStream metadata installed at `/app/share/metainfo/<app-id>.metainfo.xml` with the id matching the manifest's `app-id` apps without it are skipped.

If you want an app on my godforsaken barely solo flathub side piece, then submit a PR adding your app to the `apps.txt`.
