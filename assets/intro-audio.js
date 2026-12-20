// Community of Bots — site audio intro (vanilla JS)
// Plays /assets/intro.mp3 once per visitor (localStorage "cob_intro_played_v1").
// If the browser blocks autoplay, the intro starts on the visitor's first tap/click/key press.
// The header "Intro" button lets anyone play or stop/replay it manually at any time.
(function () {
  "use strict";

  var KEY = "cob_intro_played_v1";
  var btn = document.querySelector("[data-intro-toggle]");
  if (!btn) return;

  var label = btn.querySelector("[data-intro-label]");
  var audio = new Audio("/assets/intro.mp3");
  audio.preload = "auto";

  var pending = false;   // autoplay was blocked; waiting for first interaction
  var starting = false;  // a play() request is in flight

  function hasPlayed() {
    try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; }
  }
  function markPlayed() {
    try { localStorage.setItem(KEY, "1"); } catch (e) { /* storage unavailable */ }
  }

  function setUI(state) {
    // state: "idle" | "playing" | "pending"
    var playing = state === "playing";
    btn.classList.toggle("is-playing", playing);
    btn.classList.toggle("is-pending", state === "pending");
    btn.setAttribute("aria-pressed", playing ? "true" : "false");
    btn.setAttribute("aria-label", playing ? "Stop site audio intro" : "Play site audio intro");
    if (label) label.textContent = playing ? "\u25A0 Stop" : "\u25B6 Intro";
    btn.title = state === "pending"
      ? "Tap anywhere to hear the intro"
      : (playing ? "Stop intro" : "Play intro");
  }

  function removeFirstInteractionListeners() {
    document.removeEventListener("pointerdown", onFirstInteraction, true);
    document.removeEventListener("keydown", onFirstInteraction, true);
    pending = false;
  }

  function isButtonEvent(e) {
    return e.target && btn.contains(e.target);
  }

  function start(fromAuto) {
    if (starting) return;
    starting = true;
    try { audio.currentTime = 0; } catch (e) {}
    var p;
    try { p = audio.play(); } catch (e) { p = null; starting = false; }
    if (p && typeof p.then === "function") {
      p.then(function () {
        starting = false;
        markPlayed();
        removeFirstInteractionListeners();
        setUI("playing");
      }).catch(function () {
        starting = false;
        if (fromAuto && !pending) {
          pending = true;
          document.addEventListener("pointerdown", onFirstInteraction, true);
          document.addEventListener("keydown", onFirstInteraction, true);
          setUI("pending");
        } else {
          setUI(pending ? "pending" : "idle");
        }
      });
    } else if (p === undefined && !audio.paused) {
      // Older browsers: play() returns nothing
      starting = false;
      markPlayed();
      removeFirstInteractionListeners();
      setUI("playing");
    }
  }

  function onFirstInteraction(e) {
    if (!pending) return;
    // The button handles its own clicks, so don't double-trigger here.
    if (isButtonEvent(e)) return;
    if (e.type === "keydown") {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (["Shift", "Control", "Alt", "Meta", "Tab", "Escape"].indexOf(e.key) !== -1) return;
    }
    start(false);
  }

  function stop() {
    audio.pause();
    try { audio.currentTime = 0; } catch (e) {}
    setUI("idle");
  }

  btn.addEventListener("click", function () {
    if (!audio.paused && !audio.ended) {
      stop();
      return;
    }
    // Manual play: cancel any pending first-interaction auto-start and count as heard.
    removeFirstInteractionListeners();
    markPlayed();
    start(false);
  });

  audio.addEventListener("ended", function () { setUI("idle"); });
  audio.addEventListener("pause", function () {
    if (!audio.ended) setUI(pending ? "pending" : "idle");
  });

  btn.hidden = false;
  setUI("idle");

  if (!hasPlayed()) start(true);
})();
