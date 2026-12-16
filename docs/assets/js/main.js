/* =========================================================
   符卡作业簿 · 官网脚本
   雪花飘落 / 导航 / 入场动画 / 复制校验和
   ========================================================= */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------ 雪 ------------------------------ */
  function initSnow() {
    var canvas = document.getElementById("snow");
    if (!canvas || reduceMotion) return;

    var ctx = canvas.getContext("2d");
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = 0, h = 0;
    var layers = [[], [], []];

    // 远处的雪点：柔和、模糊，负责“密度”和空气感。
    function makeDot(size) {
      var scale = 2;
      var c = document.createElement("canvas");
      c.width = c.height = Math.ceil(size * scale);
      var g = c.getContext("2d");
      g.scale(scale, scale);
      var cx = size / 2;
      var grad = g.createRadialGradient(cx, cx, 0, cx, cx, size / 2);
      grad.addColorStop(0, "rgba(245,252,255,0.95)");
      grad.addColorStop(0.35, "rgba(235,248,255,0.55)");
      grad.addColorStop(1, "rgba(235,248,255,0)");
      g.fillStyle = grad;
      g.beginPath();
      g.arc(cx, cx, size / 2, 0, Math.PI * 2);
      g.fill();
      return { canvas: c, size: size };
    }

    // 近处的六角雪花：预渲染，带柔光与分枝，避免每帧重复画路径。
    function makeCrystal(size) {
      var scale = 2;
      var c = document.createElement("canvas");
      c.width = c.height = Math.ceil(size * scale);
      var g = c.getContext("2d");
      g.scale(scale, scale);
      var cx = size / 2;
      var halo = g.createRadialGradient(cx, cx, size * 0.08, cx, cx, size * 0.5);
      halo.addColorStop(0, "rgba(238,249,255,0.30)");
      halo.addColorStop(0.6, "rgba(226,243,255,0.10)");
      halo.addColorStop(1, "rgba(226,243,255,0)");
      g.fillStyle = halo;
      g.beginPath();
      g.arc(cx, cx, size * 0.5, 0, Math.PI * 2);
      g.fill();

      g.translate(cx, cx);
      g.strokeStyle = "rgba(255,255,255,0.96)";
      g.fillStyle = "rgba(255,255,255,0.98)";
      g.lineWidth = Math.max(0.6, size * 0.022);
      g.lineCap = "round";
      g.shadowColor = "rgba(210,238,255,0.9)";
      g.shadowBlur = size * 0.13;

      var r = size * 0.40;
      g.beginPath();
      for (var i = 0; i < 6; i++) {
        var a = i * Math.PI / 3;
        var ex = Math.cos(a) * r;
        var ey = Math.sin(a) * r;
        g.moveTo(0, 0);
        g.lineTo(ex, ey);
        // 两段分枝，给雪花一点“结晶”感。
        for (var k = 0; k < 2; k++) {
          var f = k === 0 ? 0.55 : 0.8;
          var bx = ex * f;
          var by = ey * f;
          var len = r * (0.26 - k * 0.05);
          for (var side = -1; side <= 1; side += 2) {
            var ba = a + side * 0.58;
            g.moveTo(bx, by);
            g.lineTo(bx + Math.cos(ba) * len, by + Math.sin(ba) * len);
          }
        }
      }
      g.stroke();
      g.beginPath();
      g.arc(0, 0, Math.max(0.7, size * 0.035), 0, Math.PI * 2);
      g.fill();
      return { canvas: c, size: size };
    }

    var DOTS = [makeDot(8), makeDot(12), makeDot(18)];
    var CRYSTALS = [makeCrystal(18), makeCrystal(26), makeCrystal(38), makeCrystal(52)];

    // 0 远 / 1 中 / 2 近：尺寸、亮度、速度、风感逐层增强。
    var PROFILE = [
      { dot: true, size0: 3, size1: 8, alpha0: 0.16, alpha1: 0.30, vy0: 0.18, vy1: 0.36, wind: 0.35, sway: 0.18 },
      { dot: false, size0: 10, size1: 20, alpha0: 0.22, alpha1: 0.42, vy0: 0.36, vy1: 0.72, wind: 0.75, sway: 0.34 },
      { dot: false, size0: 18, size1: 34, alpha0: 0.32, alpha1: 0.58, vy0: 0.55, vy1: 1.15, wind: 1.1, sway: 0.52 }
    ];

    function pick(arr) { return arr[(Math.random() * arr.length) | 0]; }

    function newFlake(layer, spread) {
      var f = PROFILE[layer];
      var size = f.size0 + Math.random() * (f.size1 - f.size0);
      return {
        x: Math.random() * w,
        y: spread ? Math.random() * h : -size,
        size: size,
        sprite: f.dot ? pick(DOTS) : (layer === 1 ? pick([CRYSTALS[0], CRYSTALS[1]]) : pick([CRYSTALS[2], CRYSTALS[3]])),
        vx: -0.16 + Math.random() * 0.32,
        vy: f.vy0 + Math.random() * (f.vy1 - f.vy0),
        rot: Math.random() * Math.PI * 2,
        vr: (-1 + Math.random() * 2) * 0.012,
        sway: Math.random() * Math.PI * 2,
        swaySpeed: 0.006 + Math.random() * 0.016,
        swayAmp: f.sway * (0.6 + Math.random() * 0.8),
        twinkle: 0.05 + Math.random() * 0.06,
        phase: Math.random() * Math.PI * 2,
        alpha: f.alpha0 + Math.random() * (f.alpha1 - f.alpha0)
      };
    }

    function resize() {
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = w + "px";
      canvas.style.height = h + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      var count = Math.round(Math.min(200, Math.max(90, (w * h) / 11000)));
      layers = [[], [], []];
      for (var i = 0; i < count; i++) {
        var r = Math.random();
        var layer = r < 0.45 ? 0 : (r < 0.80 ? 1 : 2);
        layers[layer].push(newFlake(layer, true));
      }
    }

    function tick(now) {
      var t = (now || 0) * 0.001;
      var wind = Math.sin(t * 0.16) * 0.34 + Math.sin(t * 0.07) * 0.14;
      ctx.clearRect(0, 0, w, h);

      // 先远后近，近处雪花压在远处雪点上面。
      for (var l = 0; l < 3; l++) {
        var arr = layers[l];
        var f = PROFILE[l];
        for (var i = 0; i < arr.length; i++) {
          var p = arr[i];
          p.sway += p.swaySpeed;
          p.x += p.vx + wind * f.wind + Math.sin(p.sway) * p.swayAmp;
          p.y += p.vy;
          p.rot += p.vr;

          if (p.y > h + p.size || p.x < -p.size * 2 || p.x > w + p.size * 2) {
            arr[i] = newFlake(l, false);
            continue;
          }

          var alpha = p.alpha + Math.sin(t * 1.3 + p.phase) * p.twinkle;
          ctx.globalAlpha = Math.max(0.08, Math.min(0.95, alpha));
          ctx.save();
          ctx.translate(p.x, p.y);
          ctx.rotate(p.rot);
          ctx.drawImage(p.sprite.canvas, -p.size / 2, -p.size / 2, p.size, p.size);
          ctx.restore();
        }
      }
      ctx.globalAlpha = 1;
      requestAnimationFrame(tick);
    }

    window.addEventListener("resize", function () {
      clearTimeout(resize._t);
      resize._t = setTimeout(resize, 150);
    });
    resize();
    requestAnimationFrame(tick);
  }

  /* ------------------------------ 导航 ------------------------------ */
  function updateActiveNav() {
    var path = location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".nav-links a").forEach(function (a) {
      var href = a.getAttribute("href");
      a.classList.remove("active");
      if (!href || href.charAt(0) === "#" || href.indexOf("http") === 0) return;
      var target = href.split("#")[0];
      if (target === path || (path === "" && target === "index.html")) {
        a.classList.add("active");
      }
    });
  }

  function initNav() {
    var header = document.querySelector(".site-header");
    var toggle = document.querySelector(".nav-toggle");
    var links = document.querySelector(".nav-links");

    if (header) {
      var onScroll = function () {
        if (window.scrollY > 12) header.classList.add("scrolled");
        else header.classList.remove("scrolled");
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    if (toggle && links) {
      toggle.addEventListener("click", function () {
        links.classList.toggle("open");
        toggle.setAttribute("aria-expanded", links.classList.contains("open") ? "true" : "false");
      });
    }

    // 当前页高亮
    var path = location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".nav-links a").forEach(function (a) {
      var href = a.getAttribute("href");
      if (!href || href.charAt(0) === "#" || href.indexOf("http") === 0) return;
      if (href === path || (path === "" && href === "index.html")) {
        a.classList.add("active");
      }
    });
  }

  /* ------------------------------ 入场动画 ------------------------------ */
  function initReveal() {
    var items = document.querySelectorAll(".reveal");
    if (!items.length) return;
    if (!("IntersectionObserver" in window) || reduceMotion) {
      items.forEach(function (el) { el.classList.add("visible"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("visible");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -8% 0px" });
    items.forEach(function (el) { io.observe(el); });
  }

  /* ------------------------------ 复制 ------------------------------ */
  function initCopy() {
    document.querySelectorAll("[data-copy]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var text = btn.getAttribute("data-copy");
        var done = function () {
          var old = btn.textContent;
          btn.textContent = "已复制";
          setTimeout(function () { btn.textContent = old; }, 1400);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, function () {});
        } else {
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try { document.execCommand("copy"); done(); } catch (e) {}
          document.body.removeChild(ta);
        }
      });
    });
  }

  /* ------------------------------ 年份 ------------------------------ */
  function initYear() {
    document.querySelectorAll("[data-year]").forEach(function (el) {
      el.textContent = new Date().getFullYear();
    });
  }

  /* ------------------------------ 新版发布预告 ------------------------------ */
  var COUNTDOWN_TIMER = null;
  var HERO_STATE = null;

  function releaseConfig() {
    return window.SPELLCARD_SITE || {};
  }

  function releaseTargetTime() {
    var value = Date.parse(String(releaseConfig().nextReleaseAt || ""));
    return isFinite(value) ? value : 0;
  }

  function pad2(value) {
    return (value < 10 ? "0" : "") + value;
  }

  function updateReleaseWidgets() {
    var cfg = releaseConfig();
    var target = releaseTargetTime();
    var now = Date.now();
    var total = target ? Math.max(0, target - now) : 0;
    var seconds = Math.floor(total / 1000);
    var days = Math.floor(seconds / 86400);
    seconds -= days * 86400;
    var hours = Math.floor(seconds / 3600);
    seconds -= hours * 3600;
    var minutes = Math.floor(seconds / 60);
    seconds -= minutes * 60;
    var reached = target > 0 && now >= target;
    var values = { days: days, hours: hours, minutes: minutes, seconds: seconds };

    document.querySelectorAll("[data-countdown]").forEach(function (box) {
      Object.keys(values).forEach(function (key) {
        var cell = box.querySelector('[data-cd="' + key + '"]');
        if (cell) cell.textContent = pad2(values[key]);
      });
      box.setAttribute("data-state", reached ? "reached" : "waiting");
      if (target) {
        box.setAttribute(
          "aria-label",
          "距新版发布还有 " + days + " 天 " + hours + " 小时 " + minutes + " 分钟"
        );
      }
    });

    document.querySelectorAll("[data-countdown-caption]").forEach(function (el) {
      el.textContent = reached
        ? String(cfg.nextReleaseReachedLabel || "发布时刻已到")
        : String(cfg.nextReleaseLabel || "距新版发布");
    });

    var eta = String(cfg.nextReleaseEta || "");
    if (eta) {
      document.querySelectorAll("[data-release-eta]").forEach(function (el) {
        el.textContent = eta;
      });
    }
  }

  function syncReleaseTicker() {
    if (!document.querySelector("[data-countdown]")) {
      if (COUNTDOWN_TIMER) {
        clearInterval(COUNTDOWN_TIMER);
        COUNTDOWN_TIMER = null;
      }
      return;
    }
    updateReleaseWidgets();
    if (!COUNTDOWN_TIMER) COUNTDOWN_TIMER = setInterval(updateReleaseWidgets, 1000);
  }

  /* ------------------------------ 首页 Hero 轮播 ------------------------------ */
  function initHeroCarousel() {
    if (HERO_STATE && HERO_STATE.cleanup) HERO_STATE.cleanup();
    HERO_STATE = null;

    var root = document.querySelector(".hero-carousel");
    if (!root) return;

    var track = root.querySelector(".hero-track");
    var slides = Array.prototype.slice.call(root.querySelectorAll(".hero-slide"));
    if (!track || slides.length < 2) return;

    var dots = Array.prototype.slice.call(root.querySelectorAll("[data-hero-dot]"));
    var prev = root.querySelector("[data-hero-prev]");
    var next = root.querySelector("[data-hero-next]");
    var pause = root.querySelector("[data-hero-pause]");
    var count = root.querySelector("[data-hero-count]");
    var interval = Math.max(4000, parseInt(releaseConfig().heroIntervalMs, 10) || 8000);
    var state = {
      index: 0,
      timer: null,
      hovered: false,
      focused: false,
      paused: false
    };

    if (pause && reduceMotion) pause.hidden = true;

    function schedule() {
      if (state.timer) {
        clearTimeout(state.timer);
        state.timer = null;
      }
      if (reduceMotion || state.paused || state.hovered || state.focused || document.hidden) return;
      state.timer = setTimeout(function () {
        go(state.index + 1);
      }, interval);
    }

    function render() {
      track.style.transform = "translate3d(-" + (state.index * 100) + "%, 0, 0)";
      slides.forEach(function (slide, i) {
        var active = i === state.index;
        slide.classList.toggle("is-active", active);
        slide.setAttribute("aria-hidden", active ? "false" : "true");
        if (active) slide.removeAttribute("inert");
        else slide.setAttribute("inert", "");
      });
      dots.forEach(function (dot, i) {
        var active = i === state.index;
        dot.classList.toggle("is-active", active);
        dot.setAttribute("aria-current", active ? "true" : "false");
      });
      root.classList.toggle("is-event", state.index === 0);
      if (count) count.textContent = pad2(state.index + 1) + " / " + pad2(slides.length);
      if (pause) {
        pause.setAttribute("aria-pressed", state.paused ? "true" : "false");
        pause.setAttribute("aria-label", state.paused ? "继续自动切换" : "暂停自动切换");
        pause.textContent = state.paused ? "▶" : "⏸";
      }
    }

    function go(index) {
      state.index = ((index % slides.length) + slides.length) % slides.length;
      render();
      schedule();
    }

    function onVisibility() {
      if (document.hidden) {
        if (state.timer) {
          clearTimeout(state.timer);
          state.timer = null;
        }
      } else {
        schedule();
      }
    }

    if (prev) prev.addEventListener("click", function () { go(state.index - 1); });
    if (next) next.addEventListener("click", function () { go(state.index + 1); });
    dots.forEach(function (dot, i) {
      dot.addEventListener("click", function () { go(i); });
    });
    if (pause) {
      pause.addEventListener("click", function () {
        state.paused = !state.paused;
        render();
        schedule();
      });
    }
    root.querySelectorAll("[data-hero-goto]").forEach(function (button) {
      button.addEventListener("click", function () {
        var target = parseInt(button.getAttribute("data-hero-goto"), 10);
        if (!isNaN(target)) go(target);
      });
    });
    root.addEventListener("mouseenter", function () {
      state.hovered = true;
      schedule();
    });
    root.addEventListener("mouseleave", function () {
      state.hovered = false;
      schedule();
    });
    root.addEventListener("focusin", function () {
      state.focused = true;
      schedule();
    });
    root.addEventListener("focusout", function () {
      state.focused = false;
      schedule();
    });
    root.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        go(state.index - 1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        go(state.index + 1);
      }
    });

    var touchStartX = null;
    var touchStartY = null;
    root.addEventListener("touchstart", function (event) {
      if (event.touches.length !== 1) return;
      touchStartX = event.touches[0].clientX;
      touchStartY = event.touches[0].clientY;
    }, { passive: true });
    root.addEventListener("touchend", function (event) {
      if (touchStartX === null) return;
      var touch = event.changedTouches[0];
      var dx = touch.clientX - touchStartX;
      var dy = touch.clientY - touchStartY;
      touchStartX = null;
      if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) go(state.index + (dx < 0 ? 1 : -1));
    }, { passive: true });

    document.addEventListener("visibilitychange", onVisibility);

    HERO_STATE = {
      go: function (index) { go(index); },
      cleanup: function () {
        if (state.timer) {
          clearTimeout(state.timer);
          state.timer = null;
        }
        document.removeEventListener("visibilitychange", onVisibility);
      }
    };

    render();
    schedule();
  }

  function initHeroHashBridge() {
    document.addEventListener("click", function (event) {
      var anchor = event.target && event.target.closest
        ? event.target.closest('a[href$="#whats-next"]')
        : null;
      if (!anchor || !HERO_STATE) return;
      HERO_STATE.go(0);
    });
  }

  /* ------------------------------ 背景音乐 ------------------------------ */
  var BGM_KEY = "spellcard-bgm-v1";
  var BGM_TRACKS = [
    { src: "assets/audio/bgm-1.mp3", name: "曲目一" },
    { src: "assets/audio/bgm-2.mp3", name: "曲目二" }
  ];

  function readBgmState() {
    try {
      var raw = sessionStorage.getItem(BGM_KEY);
      if (!raw) return null;
      var s = JSON.parse(raw);
      return s && typeof s === "object" ? s : null;
    } catch (e) {
      return null;
    }
  }

  function saveBgmState(state) {
    try { sessionStorage.setItem(BGM_KEY, JSON.stringify(state)); } catch (e) {}
  }

  function initBgm() {
    // 每次真正打开/刷新页面都重新随机一首；站内无刷新换页不会重跑这里
    var index = Math.floor(Math.random() * BGM_TRACKS.length);
    var desired = true;
    var pendingTime = 0;

    var audio = new Audio();
    audio.preload = "auto";
    audio.volume = 0.5;
    audio.loop = false;
    audio.autoplay = true;
    audio.setAttribute("playsinline", "");
    audio.src = BGM_TRACKS[index].src;

    var player = document.createElement("div");
    player.className = "bgm-player";
    player.id = "bgm-player";
    player.innerHTML = [
      '<button class="bgm-disc" type="button" aria-label="播放背景音乐" title="点一下播放 / 暂停">',
      '  <span class="bgm-hole" aria-hidden="true"></span>',
      '</button>',
      '<button class="bgm-next" type="button" aria-label="下一首" title="下一首">⏭</button>',
      '<span class="bgm-tip" aria-live="polite">背景音乐</span>'
    ].join("");
    document.body.appendChild(player);
    // 把 audio 挂到 DOM 里（隐藏），方便调试和检查播放状态
    audio.style.display = "none";
    audio.setAttribute("aria-hidden", "true");
    player.appendChild(audio);

    var disc = player.querySelector(".bgm-disc");
    var nextBtn = player.querySelector(".bgm-next");
    var tip = player.querySelector(".bgm-tip");
    var restored = false;
    var lastSave = 0;

    function persist(force) {
      var now = Date.now();
      if (!force && now - lastSave < 900) return;
      lastSave = now;
      saveBgmState({ index: index, time: audio.currentTime || 0, playing: desired });
    }

    function updateUi() {
      var playing = !audio.paused;
      player.classList.toggle("playing", playing);
      player.classList.toggle("needs-tap", !playing && desired);
      disc.setAttribute("aria-label", playing ? "暂停背景音乐" : "播放背景音乐");
      if (playing) {
        tip.textContent = "♪ " + BGM_TRACKS[index].name;
      } else {
        tip.textContent = "背景音乐";
      }
    }

    function play(force) {
      desired = true;
      audio.muted = false;
      var p = audio.play();
      if (p && p.catch) {
        p.catch(function () {
          // 浏览器策略拦截时保持安静，等用户第一次点击/按键再起播
          updateUi();
        });
      }
    }

    function pause() {
      desired = false;
      audio.pause();
      player.classList.remove("needs-tap");
      persist(true);
      updateUi();
    }

    function load(i, keepPlaying) {
      index = (i + BGM_TRACKS.length) % BGM_TRACKS.length;
      audio.src = BGM_TRACKS[index].src;
      audio.currentTime = 0;
      persist(true);
      audio.muted = false;
      if (keepPlaying || desired) play();
      updateUi();
    }

    disc.addEventListener("click", function () {
      if (audio.paused || audio.muted) play(true);
      else pause();
    });
    nextBtn.addEventListener("click", function () { load(index + 1, true); });

    audio.addEventListener("play", function () { persist(true); updateUi(); });
    audio.addEventListener("pause", updateUi);
    audio.addEventListener("ended", function () { load(index + 1, true); });
    audio.addEventListener("timeupdate", function () { persist(false); });
    audio.addEventListener("loadedmetadata", function () {
      if (!restored && pendingTime > 0) {
        try {
          audio.currentTime = Math.min(pendingTime, Math.max(0, (audio.duration || pendingTime) - 0.5));
        } catch (e) {}
      }
      restored = true;
      if (desired && audio.paused) play(false);
      updateUi();
    });
    audio.addEventListener("canplay", function () {
      if (desired && audio.paused) play(false);
    });
    player.addEventListener("pointerdown", function () { persist(true); });
    window.addEventListener("pagehide", function () { persist(true); });
    document.addEventListener("visibilitychange", function () { persist(true); });

    // 自动播放被拦截时：用户第一次点击 / 按键 / 触摸 / 滚动，都尝试起播
    var unlocked = false;
    function cleanupUnlock() {
      if (unlocked) return;
      unlocked = true;
      window.removeEventListener("pointerdown", unlock, true);
      window.removeEventListener("keydown", unlock, true);
      window.removeEventListener("touchstart", unlock, true);
      window.removeEventListener("wheel", unlock, true);
      window.removeEventListener("touchmove", unlock, true);
      window.removeEventListener("scroll", unlock, true);
    }

    function unlock(ev) {
      if (ev && ev.target && ev.target.closest && ev.target.closest("#bgm-player")) return;
      audio.muted = false;
      if (audio.paused) {
        var p = audio.play();
        if (p && p.then) {
          p.then(cleanupUnlock).catch(function () {});
        }
      } else {
        cleanupUnlock();
      }
      updateUi();
    }
    window.addEventListener("pointerdown", unlock, true);
    window.addEventListener("keydown", unlock, true);
    window.addEventListener("touchstart", unlock, true);
    window.addEventListener("wheel", unlock, { capture: true, passive: true });
    window.addEventListener("touchmove", unlock, { capture: true, passive: true });
    window.addEventListener("scroll", unlock, { capture: true, passive: true });
    audio.addEventListener("playing", cleanupUnlock, { once: true });

    document.addEventListener("visibilitychange", function () {
      persist(true);
      if (!document.hidden && desired && audio.paused) play(false);
    });
    window.addEventListener("pageshow", function () {
      if (desired && audio.paused) play(false);
    });

    if (desired) play(false);
    persist(true);
    updateUi();
  }

  /* ------------------------------ 站内无刷新跳转 ------------------------------ */
  function refreshPage() {
    updateActiveNav();
    initReveal();
    initCopy();
    initYear();
    syncReleaseTicker();
    initHeroCarousel();
  }

  function initRouter() {
    // 本地双击（file://）时 fetch 会被浏览器拦住，退回普通跳转
    if (location.protocol === "file:") return;
    var main = document.querySelector("main");
    if (!main) return;
    var loading = false;

    function internalUrl(a) {
      if (!a || a.target === "_blank" || a.hasAttribute("download")) return null;
      var href = a.getAttribute("href");
      if (!href || href.charAt(0) === "#" || /^(mailto|tel|javascript):/i.test(href)) return null;
      var url;
      try { url = new URL(href, location.href); } catch (e) { return null; }
      if (url.origin !== location.origin) return null;
      if (!/\.html?$/.test(url.pathname) && !/\/$/.test(url.pathname)) return null;
      return url;
    }

    function swap(html, url, push) {
      var doc = new DOMParser().parseFromString(html, "text/html");
      var nextMain = doc.querySelector("main");
      if (!nextMain) { location.href = url.href; return; }
      main.innerHTML = nextMain.innerHTML;
      var nextFooter = doc.querySelector("footer");
      var curFooter = document.querySelector("footer");
      if (nextFooter && curFooter) curFooter.innerHTML = nextFooter.innerHTML;
      if (doc.title) document.title = doc.title;
      var nd = doc.querySelector('meta[name="description"]');
      var cd = document.querySelector('meta[name="description"]');
      if (nd && cd) cd.setAttribute("content", nd.getAttribute("content") || "");
      if (push) history.pushState({}, "", url.href);
      refreshPage();
      if (url.hash) {
        var el = document.getElementById(url.hash.slice(1));
        if (el) el.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
        else window.scrollTo(0, 0);
      } else {
        window.scrollTo(0, 0);
      }
    }

    function go(url, push) {
      if (loading) return;
      loading = true;
      fetch(url.href, { cache: "no-store" })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
        .then(function (html) { swap(html, url, push); })
        .catch(function () { location.href = url.href; })
        .finally(function () { loading = false; });
    }

    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target && e.target.closest ? e.target.closest("a") : null;
      var url = internalUrl(a);
      if (!url) return;
      if (url.pathname === location.pathname && url.search === location.search && url.hash) return;
      e.preventDefault();
      var nav = document.querySelector(".nav-links");
      if (nav) nav.classList.remove("open");
      go(url, true);
    });

    window.addEventListener("popstate", function () {
      go(new URL(location.href), false);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initSnow();
    initNav();
    initReveal();
    initCopy();
    initYear();
    syncReleaseTicker();
    initHeroCarousel();
    initBgm();
    initRouter();
    initHeroHashBridge();
  });
})();
