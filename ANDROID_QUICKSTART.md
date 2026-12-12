# Using the simulator on an Android tablet

From version 0.5.1 the simulator runs completely inside the web browser. **No Termux, Python or Node.js installation is needed on the tablet.**

1. Open **Chrome** on the tablet.
2. Go to the simulator web address (the Vercel link shown in the GitHub repository's description / README).
3. Wait for the first load (about 10 MB is downloaded once; later visits are faster).
4. Optional: open Chrome's **⋮** menu → **Add to Home screen** (or **Install app**). The simulator then opens full-screen like a normal app.
5. Turn the tablet to **landscape** for the best view of the DCS screens.

Tips

- An internet connection is needed when the app opens. After it has started, the simulation runs on the tablet itself.
- Use **Pause**, **1× / 2× / 5×** at the top right to control simulation speed, and **Reset** to start again.
- Each tablet runs its own independent simulation; reloading the page resets it.

## Advanced: running the source code locally

See `README.md` for running the optional Python API server or the frontend development server on a computer.

This is a local training simulation only; it has no live DCS connection.
