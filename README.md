# Isdalen Discovery: cloud render

The Isdalen discovery scene (29 Nov 1970), built in code with three.js on the Lemo-Opuscar toolkit and rendered on GitHub Actions (WebGL on SwiftShader).

- `scene/index.html`: the scene. `window.render(t)` draws second `t`; `?f0=&f1=` limits it to a frame range.
- Actions → **Render stills** → Run workflow: renders the listed seconds as JPGs (artifact `stills`).
