# Nova — exported avatar

The companion character is **not drawn in this repository**. It is an avatar
authored in [Bible Strong Avatar Lab](https://avatars.bible-strong.app/) and
rendered here by that project's own MIT-licensed runtime
(`@bible-strong/avatar-web`, served unmodified from
`static/vendor/bible-strong/`).

## The file this directory expects

```
static/companion/nova.avatar.json
```

Export it from the studio:

1. Open <https://avatars.bible-strong.app/>.
2. Select the **Nova** avatar (or edit it to taste: body, face, eye
   proportions, colours, outline, nose, mouth, perspective).
3. Choose **Export**. The studio downloads `<name>.avatar.json`.
4. Save it here as `nova.avatar.json`.

Nothing else in the page has to change. On the next load the sidebar stage and
the floating companion render that file through the official runtime.

Until the file exists, the companion says it is not installed and offers
**Load .avatar.json** in its controls. A file loaded there is validated by the
runtime's own `readCharacter` and kept in this browser's `localStorage`
(`novacontrol.companion.avatarFile`), so the exported file is not strictly
required for a local trial — but the exported file is the supported
installation, and the browser copy is the one that was hand-loaded.

No substitute character is generated when the file is absent. Do not add one.

## Licence

* The Studio (`avatars.bible-strong.app`, repository
  `smontlouis/bible-strong-avatar-lab`) is **AGPL-3.0**. No Studio code is
  copied into this project and the Studio is not embedded.
* The runtime packages used here — `@bible-strong/avatar-web@1.3.0` and
  `@bible-strong/avatar-core@1.3.0` — are **MIT**. Their `LICENSE` files are
  kept beside the vendored files.
* The exported `.avatar.json` is your data, authored with the Studio.
