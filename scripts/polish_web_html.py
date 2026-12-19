"""Post-process Pygbag's generated index.html with a themed CatHunter loading screen."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent))
from loader_art import intro_css

LOADER_STYLE = """
        html, body {
            background-color: #0b0e18 !important;
            overflow: hidden;
            overscroll-behavior: none;
            touch-action: none;
            margin: 0;
            padding: 0;
            width: 100%;
            height: 100dvh;
        }

        canvas.emscripten {
            touch-action: none;
            -webkit-user-select: none;
            user-select: none;
            -webkit-touch-callout: none;
            background-color: #0b0e18;
            position: fixed !important;
            inset: 0 !important;
            margin: auto !important;
        }

        #ch-rotate-pill {
            display: none;
            position: fixed;
            bottom: max(12px, env(safe-area-inset-bottom));
            left: 50%;
            transform: translateX(-50%);
            z-index: 99980;
            background: #0e0c24;
            color: #fff5d3;
            border-bottom: 2px solid #ffc257;
            padding: 7px 14px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 11px;
            font-weight: 700;
            white-space: nowrap;
            pointer-events: none;
        }

        #ch-rotate-pill.visible {
            display: block;
        }

        #infobox, #transfer {
            opacity: 0 !important;
            pointer-events: none !important;
        }

        #cathunter-loader {
            /* Scale from a 270px-tall scene, with space for the skyline on narrow phones. */
            --px: min(.37vh, .63vw);
            --ground: 75%;
            position: fixed;
            inset: 0;
            z-index: 99990;
            overflow: hidden;
            background: #0e0c24;
            color: #fff5d3;
            font: bold clamp(12px, 2.1vh, 20px) monospace;
            text-align: center;
            image-rendering: pixelated;
            transition: opacity .32s ease-out;
        }
        #cathunter-loader.fade-out { opacity: 0; pointer-events: none; }
        .ch-scene {
            position: absolute;
            inset: 0 0 auto;
            height: var(--ground);
            background: var(--sky) center bottom / cover no-repeat;
        }
        .ch-moon {
            position: absolute;
            right: 8%;
            top: 8%;
            width: calc(66 * var(--px));
            aspect-ratio: 1;
            background: var(--moon) center / contain no-repeat;
        }
        .ch-logo {
            position: absolute;
            top: 43%;
            left: 50%;
            transform: translate(-50%, -50%);
            width: min(84vw, 79vh);
            aspect-ratio: 246 / 119;
            background: var(--logo) center / contain no-repeat;
        }
        .ch-street {
            --length: calc(512 * var(--px));
            position: absolute;
            bottom: 0;
            width: calc(100% + var(--length));
            height: calc(84 * var(--px));
            background: var(--far) left bottom / var(--length) 100% repeat-x;
            animation: ch-scroll 72s linear infinite;
        }
        .ch-near { background-image: var(--near); animation-duration: 24s; }
        .ch-roof {
            --length: calc(96 * var(--px));
            top: 100%;
            height: calc(24 * var(--px));
            background-image: var(--roof);
            animation-duration: 1s;
        }
        @keyframes ch-scroll { to { transform: translateX(calc(-1 * var(--length))); } }
        .ch-cat {
            position: absolute;
            bottom: 0;
            left: 50%;
            width: calc(48 * var(--px));
            height: calc(36 * var(--px));
            margin-left: calc(-36 * var(--px));
            background: var(--cat) 0 0 / auto 100% repeat-x;
            animation: ch-gallop var(--cycle) steps(var(--frames)) infinite;
        }
        @keyframes ch-gallop { to { background-position-x: calc(-48 * var(--frames) * var(--px)); } }
        .ch-fish {
            position: absolute;
            bottom: calc(6 * var(--px));
            left: calc(50% + 16 * var(--px));
            width: calc(24 * var(--px));
            height: calc(20 * var(--px));
            background: var(--fish) center / contain no-repeat;
            animation: ch-hop .72s ease-in-out alternate infinite;
        }
        @keyframes ch-hop { to { transform: translateY(calc(-4 * var(--px))); } }
        .ch-caption {
            position: absolute;
            top: 90%;
            left: 50%;
            transform: translate(-50%, -50%);
            width: min(92%, 40em);
        }
        #ch-status { letter-spacing: .2em; text-transform: uppercase; }
        #ch-status::after {
            content: "";
            position: absolute;
            margin: .8em 0 0 .35em;
            width: .2em;
            height: .2em;
            background: #ffc257;
            animation: ch-dots 1.2s steps(1) infinite;
        }
        @keyframes ch-dots {
            33% { box-shadow: .5em 0 #ffc257; }
            66% { box-shadow: .5em 0 #ffc257, 1em 0 #ffc257; }
        }
        #ch-track {
            margin: .75em auto 0;
            width: min(56vw, 15em);
            height: max(3px, var(--px));
            background: #41315c;
        }
        #ch-bar-fill { height: 100%; background: #ffc257; }
        .ch-actions { display: none; }
        .ch-retry .ch-actions { display: flex; gap: 1em; justify-content: center; margin-top: .65em; }
        .ch-retry #ch-status { text-transform: none; letter-spacing: normal; }
        .ch-retry #ch-status::after, .ch-retry #ch-track { display: none; }
        .ch-retry .ch-caption {
            top: auto;
            bottom: max(3%, env(safe-area-inset-bottom));
            transform: translateX(-50%);
            background: #0e0c24;
            padding: .75em 0 0;
        }
        .ch-btn {
            padding: .55em 1.1em;
            background: #ffc257;
            border: none;
            color: #0e0c24;
            font: inherit;
            cursor: pointer;
            text-decoration: none;
        }
        .ch-btn:focus-visible { outline: 2px solid #fff5d3; outline-offset: 3px; }
        @media (max-aspect-ratio: 7/5) {
            .ch-moon { right: 2%; top: 2%; width: min(18vw, 17vh); }
            .ch-logo { width: min(84vw, 70vh); }
        }
        @media (max-aspect-ratio: 4/5) {
            .ch-moon { right: 4%; top: 4%; width: 18vw; }
            .ch-logo { top: 49%; }
            .ch-caption { top: 87%; }
        }
        @media (prefers-reduced-motion: reduce) {
            #cathunter-loader *, #ch-status::after { animation: none; }
            #cathunter-loader { transition: none; }
        }
"""

LOADER_MARKUP = r"""
    <div id="cathunter-loader">
        <div class="ch-scene" aria-hidden="true">
            <div class="ch-moon"></div>
            <div class="ch-street"></div>
            <div class="ch-street ch-near"></div>
            <div class="ch-street ch-roof"></div>
            <div class="ch-logo"></div>
            <div class="ch-cat"></div>
            <div class="ch-fish"></div>
        </div>
        <div class="ch-caption" role="group" aria-label="CAT HUNTER">
            <div role="status" id="ch-status">Loading</div>
            <div id="ch-track" role="progressbar" aria-label="Download" hidden>
                <div id="ch-bar-fill"></div>
            </div>
            <div class="ch-actions">
                <button class="ch-btn" type="button" onclick="window.location.reload()">Retry</button>
                <a class="ch-btn" href="?-i">Debug console</a>
            </div>
        </div>
    </div>

    <div id="ch-rotate-pill">Rotate horizontally for fullscreen</div>

    <script>
    (() => {
        let audioCtx = null;
        let htmlAudioUnlocked = false;
        const SILENT_WAV = "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";
        const resumeKnownCtx = (ctx) => {
            if (ctx && typeof ctx.resume === "function" && ctx.state !== "running") {
                Promise.resolve(ctx.resume()).catch(() => {});
            }
        };
        const setPlaybackSession = () => {
            try {
                if (navigator.audioSession && navigator.audioSession.type !== "playback") {
                    navigator.audioSession.type = "playback";
                }
            } catch (_) {}
            if (!htmlAudioUnlocked) {
                htmlAudioUnlocked = true;
                try {
                    const el = new Audio(SILENT_WAV);
                    el.setAttribute("playsinline", "");
                    el.volume = 0.01;
                    Promise.resolve(el.play()).catch(() => { htmlAudioUnlocked = false; });
                } catch (_) {
                    htmlAudioUnlocked = false;
                }
            }
        };
        window.chUnlockAudio = () => {
            setPlaybackSession();
            try {
                const AC = window.AudioContext || window.webkitAudioContext;
                if (AC && !audioCtx) {
                    audioCtx = new AC();
                }
                if (audioCtx) {
                    resumeKnownCtx(audioCtx);
                    const b = audioCtx.createBuffer(1, 1, 22050);
                    const s = audioCtx.createBufferSource();
                    s.buffer = b;
                    s.connect(audioCtx.destination);
                    s.start(0);
                }
                if (window.SDL2) resumeKnownCtx(window.SDL2.audioContext);
                if (window.Module && window.Module.SDL2) resumeKnownCtx(window.Module.SDL2.audioContext);
            } catch (_) {}
            return Boolean(audioCtx && audioCtx.state === "running");
        };
        // Fetch each authored cue once. Only retain the current decoded music loop.
        const cueTimes = /*CUE_TIMES*/{};
        // The browser can fetch the whole effects bank while Python starts.
        const bankData = fetch("audio/cues.wav").then(r => r.arrayBuffer()).catch(() => null);
        let bank = null;
        const playing = new Set();
        let music = null, theme = null, muted = false, musicToken = 0;
        const decode = async file => {
            const res = await fetch("audio/" + file);
            if (!res.ok) throw Error(res.status);
            return audioCtx.decodeAudioData(await res.arrayBuffer());
        };
        window.chPlaySfx = async name => {
            if (!audioCtx || muted) return;
            const when = audioCtx.currentTime;
            try {
                if (!cueTimes[name]) return;
                if (!bank) {
                    bank = bankData.then(bytes => bytes ? audioCtx.decodeAudioData(bytes) : decode("cues.wav"));
                }
                const buffer = await bank;
                if (muted || audioCtx.currentTime - when > 0.25) return;
                const src = audioCtx.createBufferSource();
                src.buffer = buffer;
                src.connect(audioCtx.destination);
                playing.add(src);
                src.onended = () => playing.delete(src);
                src.start(0, ...cueTimes[name]);
            } catch (e) { bank = null; }
        };
        let musicGain = null, voice = null, voiceToken = 0;
        // Warm the small compressed lines during startup. Decode only the one in use.
        const lines = new Map();
        for (const key of /*VOICE_KEYS*/[]) {
            lines.set(key, fetch("audio/voice_" + key + ".mp3", {priority: "low"})
                .then(r => r.ok ? r.arrayBuffer() : null).catch(() => null));
        }
        const duck = level => {
            if (musicGain) musicGain.gain.setTargetAtTime(level, audioCtx.currentTime, .08);
        };
        window.chNarrate = async key => {
            const token = ++voiceToken;
            if (voice) {
                voice.stop();
                voice = null;
            }
            duck(1);
            if (!key || muted || !audioCtx) return;
            const start = audioCtx.currentTime;
            try {
                const bytes = await lines.get(key);
                const buffer = bytes ? await audioCtx.decodeAudioData(bytes.slice(0))
                                     : await decode("voice_" + key + ".mp3");
                const offset = audioCtx.currentTime - start;
                if (muted || token !== voiceToken || offset >= buffer.duration) return;
                voice = audioCtx.createBufferSource();
                voice.buffer = buffer;
                voice.connect(audioCtx.destination);
                voice.onended = () => {
                    if (token === voiceToken) {
                        voice = null;
                        duck(1);
                    }
                };
                duck(.35);
                voice.start(0, offset);
            } catch (e) { if (token === voiceToken) duck(1); }
        };
        window.chSetActMusic = async (act, silent) => {
            muted = Boolean(silent);
            if (muted) for (const cue of playing) cue.stop();
            const next = muted ? null : Number(act);
            if (!audioCtx || next === theme) return;
            const tok = ++musicToken;
            theme = next;
            if (music) {
                try { music.stop(); } catch (_) {}
                music = null;
            }
            if (muted) return;
            try {
                const buffer = await decode("theme" + next + ".mp3");
                if (tok !== musicToken || theme !== next) return;
                if (music) {
                    try { music.stop(); } catch (_) {}
                    music = null;
                }
                music = audioCtx.createBufferSource();
                music.buffer = buffer;
                music.loop = true;
                const gain = musicGain = audioCtx.createGain();
                gain.gain.setValueAtTime(0, audioCtx.currentTime);
                gain.gain.linearRampToValueAtTime(voice ? .35 : 1, audioCtx.currentTime + 0.35);
                music.connect(gain);
                gain.connect(audioCtx.destination);
                music.start();
            } catch (e) { if (tok === musicToken && theme === next) theme = null; }
        };
        const unlockAudio = () => { window.chUnlockAudio(); };
        ["touchend", "pointerup", "mouseup", "click", "keydown"].forEach((ev) => {
            window.addEventListener(ev, unlockAudio, { capture: true, passive: true });
        });

        const loader = document.getElementById("cathunter-loader");
        const statusEl = document.getElementById("ch-status");
        const track = document.getElementById("ch-track");
        const barEl = document.getElementById("ch-bar-fill");
        const rotatePill = document.getElementById("ch-rotate-pill");

        if (!loader) return;
        const params = window.location.search + window.location.hash;
        const isDebug = params.includes("-i") || params.includes("debug");
        if (isDebug) {
            loader.style.display = "none";
            return;
        }

        const isMobile = (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) || ("ontouchstart" in window);
        if (window.config) {
            window.config.user_canvas_managed = 1;
            window.config.gui_divider = 1;
        }

        const getFullscreenEl = () => document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement;

        const fitCanvas = () => {
            const canvas = document.getElementById("canvas");
            if (!canvas) return;
            if (window.config) {
                window.config.user_canvas_managed = 1;
                window.config.gui_divider = 1;
            }
            const vw = Math.max(1, (window.visualViewport && window.visualViewport.width) || window.innerWidth);
            const vh = Math.max(1, (window.visualViewport && window.visualViewport.height) || window.innerHeight);

            let w = vw;
            let h = vh;
            if (!isMobile || vh > vw) {
                const ar = 16 / 9;
                h = Math.floor(w / ar);
                if (h > vh) {
                    h = vh;
                    w = Math.floor(h * ar);
                }
            }
            canvas.style.width = Math.round(w) + "px";
            canvas.style.height = Math.round(h) + "px";

            if (rotatePill) {
                const gameStarted = loader.style.display === "none" || loader.classList.contains("fade-out");
                if (gameStarted && isMobile && vh > vw) {
                    rotatePill.classList.add("visible");
                } else {
                    rotatePill.classList.remove("visible");
                }
            }
        };

        const enterFullscreenLandscape = () => {
            if (!isMobile) return;
            const root = document.documentElement;
            const reqFs = root.requestFullscreen || root.webkitRequestFullscreen || root.mozRequestFullScreen;
            const tryLockLandscape = () => {
                if (screen.orientation && screen.orientation.lock) {
                    Promise.resolve(screen.orientation.lock("landscape")).catch(() => {});
                }
            };
            if (reqFs && !getFullscreenEl()) {
                try {
                    const res = reqFs.call(root, { navigationUI: "hide" });
                    if (res && typeof res.then === "function") {
                        res.then(() => {
                            tryLockLandscape();
                            setTimeout(fitCanvas, 100);
                            setTimeout(fitCanvas, 280);
                        }).catch(() => { tryLockLandscape(); });
                    } else {
                        tryLockLandscape();
                    }
                } catch (_) {
                    tryLockLandscape();
                }
            } else {
                tryLockLandscape();
            }
            setTimeout(fitCanvas, 150);
        };

        window.addEventListener("resize", fitCanvas);
        window.addEventListener("orientationchange", () => {
            setTimeout(fitCanvas, 80);
            setTimeout(fitCanvas, 260);
            setTimeout(fitCanvas, 500);
        });
        document.addEventListener("fullscreenchange", () => setTimeout(fitCanvas, 80));
        document.addEventListener("webkitfullscreenchange", () => setTimeout(fitCanvas, 80));
        if (window.visualViewport) {
            window.visualViewport.addEventListener("resize", fitCanvas);
        }
        if (isMobile) {
            const root = document.documentElement;
            const canFs = Boolean(root.requestFullscreen || root.webkitRequestFullscreen || root.mozRequestFullScreen);
            if (canFs) {
                const onMobileGesture = () => {
                    if (!getFullscreenEl()) {
                        enterFullscreenLandscape();
                    }
                };
                window.addEventListener("touchend", onMobileGesture, { capture: true, passive: true });
                window.addEventListener("pointerup", onMobileGesture, { capture: true, passive: true });
                window.addEventListener("click", onMobileGesture, { capture: true, passive: true });
            }
        }

        let fatalError = "";
        let firstFrame = false;
        let hookedVt = false;

        window.addEventListener("error", (e) => {
            fatalError = (e && e.message) ? String(e.message) : "Runtime error";
        });
        window.addEventListener("unhandledrejection", (e) => {
            const msg = e && e.reason ? (e.reason.message || String(e.reason)) : "Unhandled error";
            fatalError = msg;
        });

        const hookPythonTerminal = () => {
            if (hookedVt) return;
            const vmObj = window.python || window.VM || window.vm;
            if (!vmObj || !vmObj.vt || !vmObj.vt.xterm) return;
            hookedVt = true;
            vmObj.vt.nodup = 0;
            const origWrite = vmObj.vt.xterm.write.bind(vmObj.vt.xterm);
            vmObj.vt.xterm.write = (chunk) => {
                if (typeof chunk === "string") {
                    const clean = chunk.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "").trim();
                    if (clean) {
                        if (clean.includes("CH: first frame")) firstFrame = true;
                        if (/Error|Exception|Traceback/i.test(clean)) {
                            fatalError = clean;
                            console.error("[CatHunter Python]", clean);
                        } else if (clean.startsWith("CH:")) {
                            console.log("[CatHunter]", clean);
                        }
                    }
                }
                return origWrite(chunk);
            };
        };

        const startMs = Date.now();

        const tickTimer = setInterval(() => {
            hookPythonTerminal();
            const infobox = document.getElementById("infobox");
            const progress = document.getElementById("progress");
            const canvas = document.getElementById("canvas");
            const elapsed = Date.now() - startMs;

            // Python can be running long before the title has been drawn.
            const ready = window.__cathunter_ready === true || firstFrame;
            if (!ready) {
                const total = Number(progress?.max);
                const value = Number(progress?.value);
                const downloading = value > 0 && total > value && infobox?.style.display !== "none";
                track.hidden = !downloading;
                if (downloading) {
                    const pct = Math.floor(value / total * 100);
                    barEl.style.width = pct + "%";
                    track.setAttribute("aria-valuenow", pct);
                }
                if (fatalError || elapsed >= 45000) {
                    loader.classList.add("ch-retry");
                    const message = fatalError ? "The game couldn’t load." : "Still loading. Check your connection.";
                    if (statusEl.textContent !== message) statusEl.textContent = message;
                }
                return;
            }

            if (!canvas) return;
            clearInterval(tickTimer);
            fitCanvas();
            requestAnimationFrame(() => {
                loader.classList.add("fade-out");
                setTimeout(() => {
                    loader.style.display = "none";
                    fitCanvas();
                }, 350);
            });
        }, 150);
    })();
    </script>
"""


def polish_html(html: str) -> str:
    """Inject the CatHunter loading screen and mobile fullscreen/landscape styles."""
    out = html
    out = out.replace(
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">',
    )
    out = out.replace('<meta name="viewport" content="height=device-height, initial-scale=1.0">\n', "")
    out = out.replace('<meta name="viewport" content="height=device-height, initial-scale=1.0">', "")
    if "apple-mobile-web-app-status-bar-style" not in out:
        out = out.replace(
            '<meta name="apple-mobile-web-app-capable" content="yes"/>',
            '<meta name="apple-mobile-web-app-capable" content="yes"/>\n    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n    <meta name="apple-mobile-web-app-title" content="CatHunter">',
        )

    if "</style>" in out and "@keyframes ch-gallop" not in out:
        out = out.replace("</style>", f"{LOADER_STYLE}{intro_css()}\n    </style>", 1)

    if "<body>" in out and 'id="cathunter-loader"' not in out:
        out = out.replace("<body>", f"<body>\n{LOADER_MARKUP}", 1)

    return out


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("Usage: python scripts/polish_web_html.py <path/to/index.html>", file=sys.stderr)
        return 2
    target = Path(args[0])
    audio = Path(__file__).resolve().parents[1] / "src/cathunter/assets/audio"
    dest = target.parent / "audio"
    dest.mkdir(exist_ok=True)
    for track in audio.glob("*.mp3"):
        shutil.copyfile(track, dest / track.name)
    timings = {}
    with wave.open(str(dest / "cues.wav"), "wb") as bank:
        for cue in sorted(audio.glob("*.wav")):
            with wave.open(str(cue), "rb") as clip:
                if not timings:
                    bank.setparams(clip.getparams())
                rate = clip.getframerate()
                timings[cue.stem] = [bank.tell() / rate, clip.getnframes() / rate]
                bank.writeframes(clip.readframes(clip.getnframes()))
    html = polish_html(target.read_text(encoding="utf-8"))
    voices = sorted(p.stem.removeprefix("voice_") for p in audio.glob("voice_*.mp3"))
    html = html.replace("/*VOICE_KEYS*/[]", json.dumps(voices))
    target.write_text(html.replace("/*CUE_TIMES*/{}", json.dumps(timings)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
