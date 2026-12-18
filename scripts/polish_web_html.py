"""Post-process Pygbag's generated index.html with a themed CatHunter loading screen."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import wave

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
            background: rgba(12, 18, 36, 0.92);
            color: #ffdc4e;
            border: 1.5px solid #48d2ff;
            border-radius: 999px;
            padding: 7px 14px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 11px;
            font-weight: 700;
            white-space: nowrap;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.55);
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
            position: fixed;
            inset: 0;
            z-index: 99990;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 20px;
            background: radial-gradient(circle at 50% 35%, #1c2440 0%, #0b0e18 75%);
            color: #eef2ff;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            text-align: center;
            transition: opacity 0.35s ease;
        }

        #cathunter-loader.fade-out {
            opacity: 0;
            pointer-events: none;
        }

        .ch-card {
            width: min(440px, 92vw);
            background: rgba(15, 20, 34, 0.92);
            border: 2px solid #48d2ff;
            border-radius: 12px;
            padding: 24px 22px 20px;
            box-shadow: 0 18px 48px rgba(0, 0, 0, 0.65), 0 0 24px rgba(72, 210, 255, 0.16);
        }

        .ch-mascot {
            width: 72px;
            height: 72px;
            margin: 0 auto 10px;
            animation: ch-bob 1.4s ease-in-out infinite;
            image-rendering: pixelated;
        }

        @keyframes ch-bob {
            0%, 100% { transform: translateY(0px); }
            50% { transform: translateY(-6px); }
        }

        .ch-title {
            margin: 0;
            font-size: clamp(24px, 5vw, 32px);
            font-weight: 800;
            letter-spacing: 3px;
            color: #ffdc4e;
            text-shadow: 0 3px 0 #1f142b;
        }

        .ch-subtitle {
            margin: 4px 0 18px;
            font-size: 12px;
            letter-spacing: 1.5px;
            color: #9bb4e8;
            text-transform: uppercase;
        }

        .ch-bar-wrap {
            width: 100%;
            height: 12px;
            background: #080b14;
            border: 1px solid #354770;
            border-radius: 999px;
            overflow: hidden;
            margin-bottom: 10px;
        }

        .ch-bar-fill {
            position: relative;
            height: 100%;
            width: 14%;
            background: linear-gradient(90deg, #48d2ff 0%, #ffdc4e 60%, #48d2ff 100%);
            background-size: 200% 100%;
            border-radius: 999px;
            transition: width 0.25s ease;
            animation: ch-shimmer 1.4s linear infinite;
        }

        @keyframes ch-shimmer {
            0% { background-position: 200% 0; }
            100% { background-position: 0% 0; }
        }

        .ch-status {
            font-size: 12px;
            color: #d8e4ff;
            min-height: 18px;
            margin-bottom: 6px;
            word-break: break-word;
        }

        .ch-hint {
            font-size: 11px;
            color: #7c92c4;
            min-height: 16px;
            margin-bottom: 12px;
        }

        .ch-actions {
            display: none;
            gap: 10px;
            justify-content: center;
            margin-bottom: 12px;
        }

        .ch-actions.visible {
            display: flex;
        }

        .ch-btn {
            background: #1a2442;
            color: #eef2ff;
            border: 1px solid #48d2ff;
            border-radius: 6px;
            padding: 6px 12px;
            font-family: inherit;
            font-size: 11px;
            font-weight: 700;
            cursor: pointer;
            text-decoration: none;
        }

        .ch-tips {
            border-top: 1px solid rgba(110, 140, 210, 0.25);
            padding-top: 12px;
            font-size: 11px;
            line-height: 1.55;
            color: #8ea2cc;
        }

        .ch-tips strong {
            color: #48d2ff;
        }
"""

LOADER_MARKUP = r"""
    <div id="cathunter-loader" aria-live="polite">
        <div class="ch-card">
            <svg class="ch-mascot" viewBox="0 0 16 16" xmlns="http://www.w3.org/2000/svg" shape-rendering="crispEdges">
                <rect x="4" y="1" width="2" height="3" fill="#0d0e14"/>
                <rect x="10" y="1" width="2" height="3" fill="#0d0e14"/>
                <rect x="5" y="2" width="1" height="2" fill="#f78da7"/>
                <rect x="10" y="2" width="1" height="2" fill="#f78da7"/>
                <rect x="4" y="4" width="8" height="5" fill="#0d0e14"/>
                <rect x="5" y="5" width="2" height="2" fill="#ffd93b"/>
                <rect x="9" y="5" width="2" height="2" fill="#ffd93b"/>
                <rect x="6" y="6" width="1" height="1" fill="#0d0e14"/>
                <rect x="9" y="6" width="1" height="1" fill="#0d0e14"/>
                <rect x="5" y="9" width="6" height="5" fill="#0d0e14"/>
                <rect x="6" y="9" width="4" height="1" fill="#e82a36"/>
                <rect x="7" y="10" width="2" height="3" fill="#f5f7ff"/>
                <rect x="2" y="11" width="3" height="2" fill="#0d0e14"/>
                <rect x="5" y="14" width="2" height="1" fill="#f5f7ff"/>
                <rect x="9" y="14" width="2" height="1" fill="#f5f7ff"/>
            </svg>
            <h1 class="ch-title">CAT HUNTER</h1>
            <p class="ch-subtitle">The Journey to the Top</p>
            <div class="ch-bar-wrap">
                <div class="ch-bar-fill" id="ch-bar-fill"></div>
            </div>
            <div class="ch-status" id="ch-status">Downloading Python WebAssembly runtime...</div>
            <div class="ch-hint" id="ch-hint">First load downloads ~21 MB (cached afterward)</div>
            <div class="ch-actions" id="ch-actions">
                <button class="ch-btn" type="button" onclick="window.location.reload()">Reload</button>
                <a class="ch-btn" href="?-i">Debug Console</a>
            </div>
            <div class="ch-tips">
                <div><strong>Desktop:</strong> Arrows / WASD &bull; Space Jump &bull; X Dash &bull; C Bite &bull; Shift Climb</div>
                <div><strong>Mobile:</strong> Tap anywhere to activate virtual D-pad &amp; buttons</div>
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
                const gain = audioCtx.createGain();
                gain.gain.setValueAtTime(0, audioCtx.currentTime);
                gain.gain.linearRampToValueAtTime(1, audioCtx.currentTime + 0.35);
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
        const hintEl = document.getElementById("ch-hint");
        const actionsEl = document.getElementById("ch-actions");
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
        let lastPyLine = "";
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
                        lastPyLine = clean.split(/[\r\n]+/).pop() || lastPyLine;
                        if (/Error|Exception|Traceback/i.test(clean)) {
                            fatalError = lastPyLine;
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
        let pct = 12;

        const tickTimer = setInterval(() => {
            hookPythonTerminal();
            const infobox = document.getElementById("infobox");
            const pgStatus = document.getElementById("status");
            const pgProgress = document.getElementById("progress");
            const canvas = document.getElementById("canvas");

            const elapsedSec = Math.floor((Date.now() - startMs) / 1000);
            const boxHidden = Boolean(infobox && infobox.style.display === "none");
            const canvasReady = Boolean(canvas && canvas.width > 1 && canvas.height > 1);
            const pyEnteredLoop = lastPyLine.includes("CH: entering main loop");
            const gameReady = window.__cathunter_ready === true || (canvasReady && (boxHidden || Boolean(window.python) || pyEnteredLoop));

            if (pgProgress && Number(pgProgress.max) > 0 && Number(pgProgress.value) > 0) {
                const realPct = Math.round((Number(pgProgress.value) / Number(pgProgress.max)) * 100);
                pct = Math.max(pct, Math.min(94, realPct));
            } else if (pct < 86) {
                pct += 2;
            } else if (boxHidden && pct < 96) {
                pct += 1;
            }
            if (barEl) barEl.style.width = pct + "%";

            const rawInfo = (infobox && infobox.innerText && infobox.innerText.trim()) || "";
            const rawStatus = (pgStatus && pgStatus.innerText && pgStatus.innerText.trim()) || "";
            if (statusEl) {
                if (fatalError) {
                    statusEl.textContent = "Error: " + fatalError;
                    if (actionsEl) actionsEl.classList.add("visible");
                } else if (lastPyLine.startsWith("CH:")) {
                    statusEl.textContent = lastPyLine.replace(/^CH:\s*/, "");
                } else if (boxHidden && !gameReady) {
                    statusEl.textContent = `Starting game engine... (${elapsedSec}s)`;
                } else if (rawInfo && rawInfo !== "Loading, please wait ...") {
                    statusEl.textContent = rawInfo;
                } else if (rawStatus) {
                    statusEl.textContent = rawStatus;
                }
            }

            if (hintEl && elapsedSec >= 12 && !gameReady) {
                hintEl.textContent = `Compiling WebAssembly & pygame-ce (${elapsedSec}s)... almost ready`;
            }
            if (actionsEl && elapsedSec >= 45 && !gameReady) {
                actionsEl.classList.add("visible");
            }

            if (gameReady) {
                clearInterval(tickTimer);
                if (barEl) barEl.style.width = "100%";
                if (statusEl) statusEl.textContent = "Ready!";
                fitCanvas();
                requestAnimationFrame(() => {
                    loader.classList.add("fade-out");
                    setTimeout(() => {
                        loader.style.display = "none";
                        fitCanvas();
                    }, 350);
                });
            }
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

    if "</style>" in out and "#cathunter-loader" not in out:
        out = out.replace("</style>", f"{LOADER_STYLE}\n    </style>", 1)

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
    for track in audio.glob("theme*.mp3"):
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
    target.write_text(html.replace("/*CUE_TIMES*/{}", json.dumps(timings)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
