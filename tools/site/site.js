/* Page-specific hero scenes (added Dec 2026). Each page gets a banner drawn for its topic. */
(function () {
  'use strict';
  var c = document.getElementById('hero-cv');
  if (!c || !c.getContext) return;
  var path = location.pathname.replace(/index\.html$/, '');
  var scene = c.getAttribute('data-scene') ||
    (path.indexOf('/insights') === 0 ? 'parliament' :
     path.indexOf('/about') === 0 ? 'pillars' :
     path.indexOf('/services') === 0 ? 'warroom' :
     path.indexOf('/civic') === 0 ? 'city' :
     path.indexOf('/contact') === 0 ? 'network' : '');
  if (!scene) return;            /* home and others keep the original crowd scene */
  c.id = 'scene-cv';              /* stops the default crowd scene from drawing here */

  var reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var ctx = c.getContext('2d'), W = 0, H = 0, mob = false, st = {};
  var NAVY = '#0D254C', MID = '#1E3A6B', DEEP = '#081834', GOLD = '#F9C309', CREAM = '#F6F3EC', GREEN = '#34C77B';
  function rgba(hex, a) { var n = parseInt(hex.slice(1), 16); return 'rgba(' + (n >> 16) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ',' + a + ')'; }
  function rand(a, b) { return a + Math.random() * (b - a); }

  function lights(t) {
    var sx = [0.25, 0.55, 0.85];
    for (var i = 0; i < 3; i++) {
      var a = (reduce || mob ? 0 : Math.sin(t / 2800 + i * 2.1) * 0.22) + (i - 1) * 0.12, x0 = W * sx[i], len = H * 1.15, sp = 0.12;
      ctx.fillStyle = i === 1 ? 'rgba(249,195,9,0.06)' : 'rgba(246,243,236,0.04)';
      ctx.beginPath(); ctx.moveTo(x0, -10);
      ctx.lineTo(x0 + Math.sin(a - sp) * len, Math.cos(a - sp) * len);
      ctx.lineTo(x0 + Math.sin(a + sp) * len, Math.cos(a + sp) * len);
      ctx.closePath(); ctx.fill();
    }
    if (!mob) for (var j = 0; j < 36; j++) {
      ctx.globalAlpha = 0.12 + 0.12 * Math.sin(t / 900 + j);
      ctx.fillStyle = CREAM; ctx.fillRect((j * 97.3) % W, (j * 53.7) % (H * 0.6), 1.5, 1.5);
    }
    ctx.globalAlpha = 1;
  }

  /* ---------- Insights: Parliament hemicycle ---------- */
  var parliament = {
    setup: function () {
      var cx = mob ? W * 0.5 : W * 0.74, cy = H + (mob ? 10 : 30);
      var R = mob ? Math.min(W * 0.62, H * 0.62) : Math.min(W * 0.36, H * 0.95);
      var rows = mob ? 6 : 8, seats = [];
      for (var r = 0; r < rows; r++) {
        var rad = R * (0.38 + 0.62 * r / (rows - 1)), n = Math.round(10 + r * 5);
        for (var i = 0; i < n; i++) {
          var a = Math.PI + Math.PI * (i + 0.5) / n;
          seats.push({ x: cx + Math.cos(a) * rad, y: cy + Math.sin(a) * rad, ang: i / n, row: r, gold: Math.random() < 0.33 });
        }
      }
      st = { cx: cx, cy: cy, R: R, seats: seats, dot: Math.max(2.4, R / 70) };
    },
    draw: function (t) {
      var s = st, sweep = reduce ? 2 : (t / 5200) % 1.6;
      ctx.strokeStyle = rgba(CREAM, 0.08); ctx.lineWidth = 1;
      for (var k = 1; k <= 3; k++) { ctx.beginPath(); ctx.arc(s.cx, s.cy, s.R * (0.25 + k * 0.27), Math.PI, 2 * Math.PI); ctx.stroke(); }
      for (var i = 0; i < s.seats.length; i++) {
        var p = s.seats[i], d = sweep - p.ang, lit = d > 0 && d < 0.6 ? 1 - d / 0.6 : 0, on = reduce || d > 0;
        var col = p.gold ? GOLD : CREAM, base = p.gold ? (on ? 0.85 : 0.18) : (on ? 0.32 : 0.14);
        ctx.fillStyle = rgba(col, Math.min(1, base + lit * 0.6));
        ctx.beginPath(); ctx.arc(p.x, p.y, s.dot * (1 + lit * 0.5), 0, Math.PI * 2); ctx.fill();
      }
      ctx.fillStyle = rgba(GOLD, 0.9); ctx.beginPath(); ctx.arc(s.cx, s.cy - s.R * 0.16, s.dot * 2.2, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = rgba(CREAM, 0.25); ctx.fillRect(s.cx - s.R * 0.12, s.cy - s.R * 0.1, s.R * 0.24, s.dot * 1.5);
    }
  };

  /* ---------- About: seven pillars of the Saptanga theory ---------- */
  var pillars = {
    setup: function () {
      var cx = mob ? W * 0.5 : W * 0.76, cy = mob ? H * 0.78 : H * 0.52, R = mob ? Math.min(W, H) * 0.3 : Math.min(W * 0.18, H * 0.34);
      st = { cx: cx, cy: cy, R: R, pulses: [] };
    },
    draw: function (t) {
      var s = st, rot = reduce ? 0 : t / 22000, pts = [];
      for (var i = 0; i < 7; i++) { var a = rot + i * Math.PI * 2 / 7 - Math.PI / 2; pts.push([s.cx + Math.cos(a) * s.R, s.cy + Math.sin(a) * s.R]); }
      ctx.strokeStyle = rgba(CREAM, 0.1); ctx.lineWidth = 1;
      for (var i2 = 0; i2 < 7; i2++) for (var j = i2 + 1; j < 7; j++) { ctx.beginPath(); ctx.moveTo(pts[i2][0], pts[i2][1]); ctx.lineTo(pts[j][0], pts[j][1]); ctx.stroke(); }
      ctx.strokeStyle = rgba(GOLD, 0.35); ctx.lineWidth = 1.5;
      for (var k = 0; k < 7; k++) { ctx.beginPath(); ctx.moveTo(s.cx, s.cy); ctx.lineTo(pts[k][0], pts[k][1]); ctx.stroke(); }
      ctx.strokeStyle = rgba(CREAM, 0.12); ctx.setLineDash([2, 8]);
      ctx.beginPath(); ctx.arc(s.cx, s.cy, s.R * 1.35, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
      if (!reduce && Math.random() < 0.04) { var a1 = Math.floor(Math.random() * 7), b1 = (a1 + 1 + Math.floor(Math.random() * 6)) % 7; s.pulses.push({ a: a1, b: b1, p: 0 }); }
      for (var q = s.pulses.length - 1; q >= 0; q--) {
        var pu = s.pulses[q], A = pts[pu.a], B = pts[pu.b]; pu.p += 0.012;
        ctx.fillStyle = rgba(GOLD, 1 - pu.p); ctx.beginPath(); ctx.arc(A[0] + (B[0] - A[0]) * pu.p, A[1] + (B[1] - A[1]) * pu.p, 3, 0, Math.PI * 2); ctx.fill();
        if (pu.p >= 1) s.pulses.splice(q, 1);
      }
      for (var n = 0; n < 7; n++) {
        var g = reduce ? 0.8 : 0.6 + 0.4 * Math.sin(t / 700 + n);
        ctx.fillStyle = DEEP; ctx.strokeStyle = rgba(GOLD, g); ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(pts[n][0], pts[n][1], s.R * 0.11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = rgba(CREAM, 0.9); ctx.beginPath(); ctx.arc(pts[n][0], pts[n][1], s.R * 0.035, 0, Math.PI * 2); ctx.fill();
      }
      ctx.save(); ctx.translate(s.cx, s.cy); ctx.fillStyle = rgba(GOLD, 0.95);
      for (var l = 0; l < 7; l++) { ctx.save(); ctx.rotate((l - 3) * 0.42); ctx.beginPath(); ctx.ellipse(0, -s.R * 0.16, s.R * 0.05, s.R * 0.16, 0, 0, Math.PI * 2); ctx.fill(); ctx.restore(); }
      ctx.restore();
    }
  };

  /* ---------- Services: campaign war room ---------- */
  var warroom = {
    setup: function () {
      var x0 = mob ? W * 0.08 : W * 0.56, w = mob ? W * 0.84 : W * 0.38, y1 = H - (mob ? 40 : 70), h = mob ? H * 0.32 : H * 0.6;
      var bars = []; for (var i = 0; i < 9; i++) bars.push({ v: rand(0.3, 1), ph: rand(0, 6) });
      var line = []; for (var j = 0; j <= 20; j++) line.push(0.25 + j / 20 * 0.55 + rand(-0.08, 0.08));
      st = { x0: x0, w: w, y1: y1, h: h, bars: bars, line: line };
    },
    draw: function (t) {
      var s = st;
      ctx.strokeStyle = rgba(CREAM, 0.07); ctx.lineWidth = 1;
      for (var g = 0; g <= 5; g++) { var y = s.y1 - s.h * g / 5; ctx.beginPath(); ctx.moveTo(s.x0, y); ctx.lineTo(s.x0 + s.w, y); ctx.stroke(); }
      var bw = s.w / s.bars.length;
      for (var i = 0; i < s.bars.length; i++) {
        var b = s.bars[i], v = reduce ? b.v : b.v * (0.75 + 0.25 * Math.sin(t / 1400 + b.ph)), bh = s.h * 0.75 * v;
        ctx.fillStyle = i === s.bars.length - 1 ? rgba(GOLD, 0.85) : rgba(MID, 0.95);
        ctx.fillRect(s.x0 + i * bw + bw * 0.22, s.y1 - bh, bw * 0.56, bh);
      }
      var prog = reduce ? 1 : Math.min(1, ((t / 6000) % 1.3)), nPts = Math.max(2, Math.floor(prog * s.line.length));
      ctx.strokeStyle = GOLD; ctx.lineWidth = 2.5; ctx.lineJoin = 'round'; ctx.beginPath();
      for (var k = 0; k < nPts; k++) { var px = s.x0 + s.w * k / (s.line.length - 1), py = s.y1 - s.h * s.line[k]; if (k) ctx.lineTo(px, py); else ctx.moveTo(px, py); }
      ctx.stroke();
      var lx = s.x0 + s.w * (nPts - 1) / (s.line.length - 1), ly = s.y1 - s.h * s.line[nPts - 1];
      ctx.fillStyle = GOLD; ctx.beginPath(); ctx.arc(lx, ly, 5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = rgba(GOLD, 0.4); ctx.beginPath(); ctx.arc(lx, ly, 10 + (reduce ? 0 : 4 * Math.sin(t / 300)), 0, Math.PI * 2); ctx.stroke();
      if (!mob) {
        var rx = s.x0 + s.w * 0.78, ry = s.y1 - s.h * 1.05, rr = Math.min(70, s.h * 0.22), sa = reduce ? 1 : t / 1200;
        ctx.strokeStyle = rgba(CREAM, 0.15); ctx.lineWidth = 1;
        for (var c2 = 1; c2 <= 3; c2++) { ctx.beginPath(); ctx.arc(rx, ry, rr * c2 / 3, 0, Math.PI * 2); ctx.stroke(); }
        ctx.fillStyle = rgba(GREEN, 0.25); ctx.beginPath(); ctx.moveTo(rx, ry); ctx.arc(rx, ry, rr, sa, sa + 0.6); ctx.closePath(); ctx.fill();
        ctx.fillStyle = GREEN; ctx.beginPath(); ctx.arc(rx + rr * 0.45, ry - rr * 0.3, 3, 0, Math.PI * 2); ctx.fill();
      }
    }
  };

  /* ---------- Civic: city with complaints raised and resolved ---------- */
  var city = {
    setup: function () {
      var bs = [], x = -10, k = Math.max(0.8, Math.min(1.4, W / 950));
      while (x < W + 20) { var w = rand(36, 80) * k, h = rand(60, 200) * k * (mob ? 0.7 : 1); bs.push({ x: x, w: w, h: h, col: Math.random() < 0.5 ? MID : '#17325F' }); x += w + rand(4, 10); }
      st = { bs: bs, pins: [], base: H - 4 };
    },
    draw: function (t) {
      var s = st, minX = mob ? 0 : W * 0.45;
      for (var i = 0; i < s.bs.length; i++) {
        var b = s.bs[i]; ctx.fillStyle = b.col; ctx.fillRect(b.x, s.base - b.h, b.w, b.h);
        ctx.fillStyle = rgba(CREAM, 0.1);
        for (var wy = s.base - b.h + 10; wy < s.base - 12; wy += 16) for (var wx = b.x + 8; wx < b.x + b.w - 8; wx += 14) {
          if ((Math.floor(wx * 7 + wy * 3) % 5) === 0) ctx.fillRect(wx, wy, 5, 7);
        }
      }
      ctx.fillStyle = DEEP; ctx.fillRect(0, s.base - 2, W, 6);
      if (!reduce && Math.random() < (mob ? 0.02 : 0.035)) {
        var cand = s.bs.filter(function (b) { return b.x > minX && b.x < W - 40; });
        if (cand.length) { var bb = cand[Math.floor(Math.random() * cand.length)]; s.pins.push({ x: bb.x + bb.w / 2, y: s.base - bb.h - 4, age: 0 }); }
      }
      if (reduce && !s.pins.length) s.bs.forEach(function (b, n) { if (b.x > minX && n % 3 === 0) s.pins.push({ x: b.x + b.w / 2, y: s.base - b.h - 4, age: n % 2 ? 300 : 120 }); });
      for (var q = s.pins.length - 1; q >= 0; q--) {
        var p = s.pins[q]; if (!reduce) p.age++;
        var drop = Math.min(1, p.age / 20), solved = p.age > 200, fade = p.age > 320 ? Math.max(0, 1 - (p.age - 320) / 40) : 1;
        var py = p.y - 26 * (1 - drop);
        ctx.globalAlpha = drop * fade; ctx.fillStyle = solved ? GREEN : GOLD;
        ctx.beginPath(); ctx.arc(p.x, py - 14, 9, Math.PI, 0); ctx.lineTo(p.x, py); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.arc(p.x, py - 14, 9, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = NAVY; ctx.fillStyle = NAVY; ctx.lineWidth = 2; ctx.lineCap = 'round';
        if (solved) { ctx.beginPath(); ctx.moveTo(p.x - 4, py - 14); ctx.lineTo(p.x - 1, py - 11); ctx.lineTo(p.x + 4, py - 17); ctx.stroke(); }
        else { ctx.fillRect(p.x - 1, py - 19, 2, 6); ctx.fillRect(p.x - 1, py - 11, 2, 2); }
        ctx.globalAlpha = 1;
        if (fade <= 0) s.pins.splice(q, 1);
      }
    }
  };

  /* ---------- Contact: messages flowing to one point ---------- */
  var network = {
    setup: function () {
      var cx = mob ? W * 0.5 : W * 0.76, cy = mob ? H * 0.8 : H * 0.5, nodes = [];
      for (var i = 0; i < (mob ? 14 : 24); i++) {
        var a = rand(0, Math.PI * 2), r = rand(0.35, 1) * (mob ? Math.min(W * 0.48, H * 0.4) : Math.min(W * 0.22, H * 0.45));
        nodes.push({ x: cx + Math.cos(a) * r * 1.3, y: cy + Math.sin(a) * r, ph: rand(0, 6) });
      }
      st = { cx: cx, cy: cy, nodes: nodes, msgs: [] };
    },
    draw: function (t) {
      var s = st;
      ctx.strokeStyle = rgba(CREAM, 0.09); ctx.lineWidth = 1;
      for (var i = 0; i < s.nodes.length; i++) { var n = s.nodes[i]; ctx.beginPath(); ctx.moveTo(n.x, n.y); ctx.lineTo(s.cx, s.cy); ctx.stroke(); }
      if (!reduce && Math.random() < 0.06) s.msgs.push({ n: s.nodes[Math.floor(Math.random() * s.nodes.length)], p: 0, k: Math.floor(Math.random() * 3) });
      for (var q = s.msgs.length - 1; q >= 0; q--) {
        var m = s.msgs[q]; m.p += 0.012;
        var x = m.n.x + (s.cx - m.n.x) * m.p, y = m.n.y + (s.cy - m.n.y) * m.p;
        ctx.fillStyle = m.k === 0 ? GREEN : m.k === 1 ? CREAM : GOLD;
        ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill();
        if (m.p >= 1) s.msgs.splice(q, 1);
      }
      for (var j = 0; j < s.nodes.length; j++) {
        var nd = s.nodes[j]; ctx.fillStyle = rgba(CREAM, reduce ? 0.6 : 0.4 + 0.3 * Math.sin(t / 800 + nd.ph));
        ctx.beginPath(); ctx.arc(nd.x, nd.y, 4, 0, Math.PI * 2); ctx.fill();
      }
      var pr = reduce ? 0 : (t / 1600) % 1;
      ctx.strokeStyle = rgba(GOLD, 0.6 * (1 - pr)); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(s.cx, s.cy, 16 + pr * 40, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = GOLD; ctx.beginPath(); ctx.arc(s.cx, s.cy, 14, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = NAVY; ctx.lineWidth = 2; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.rect(s.cx - 7, s.cy - 5, 14, 10); ctx.moveTo(s.cx - 7, s.cy - 5); ctx.lineTo(s.cx, s.cy + 1); ctx.lineTo(s.cx + 7, s.cy - 5); ctx.stroke();
    }
  };

  var S = { parliament: parliament, pillars: pillars, warroom: warroom, city: city, network: network }[scene];
  if (!S) return;

  function size() {
    W = c.clientWidth; H = c.clientHeight; mob = W < 700;
    var D = Math.min(window.devicePixelRatio || 1, mob ? 1.5 : 2);
    c.width = Math.round(W * D); c.height = Math.round(H * D);
    ctx.setTransform(D, 0, 0, D, 0, 0);
    S.setup();
  }
  function frame(t) {
    ctx.clearRect(0, 0, W, H);
    lights(t);
    ctx.save(); if (mob) ctx.globalAlpha = 0.7; S.draw(t); ctx.restore();
  }
  size();
  var lastW = window.innerWidth;
  window.addEventListener('resize', function () { if (Math.abs(window.innerWidth - lastW) > 4) { lastW = window.innerWidth; size(); if (reduce) frame(0); } });
  if (reduce) { frame(0); return; }
  var onScreen = true, lastT = 0;
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; }, { threshold: 0 }).observe(c);
  (function loop(t) {
    if (!document.hidden && onScreen && t - lastT >= (mob ? 33 : 16)) { lastT = t; frame(t); }
    requestAnimationFrame(loop);
  })(0);
})();

/* SAPTANGA Labs LLP website */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement;
  root.classList.add('js');
  var self = { reduce: !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) };
  var $ = function (q, el) { return (el || doc).querySelector(q); };
  var $$ = function (q, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(q)); };

  /* Menu */
  var tog = $('#tog'), mm = $('#mobile-menu');
  function setMenu(open) {
    if (!tog || !mm) return;
    tog.classList.toggle('open', open); mm.classList.toggle('open', open);
    tog.setAttribute('aria-expanded', open ? 'true' : 'false');
    tog.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    mm.setAttribute('aria-hidden', open ? 'false' : 'true');
  }
  if (tog) tog.addEventListener('click', function () { setMenu(!tog.classList.contains('open')); });
  $$('[data-close]').forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });
  doc.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });

  /* Scroll reveal */
  var rv = $$('.rv');
  if (self.reduce || !('IntersectionObserver' in window)) rv.forEach(function (e) { e.classList.add('shown'); });
  else {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('shown'); io.unobserve(e.target); } });
    }, { threshold: 0.08, rootMargin: '0px 0px -6% 0px' });
    rv.forEach(function (e) { io.observe(e); });
  }

  /* Counters */
  var counters = $$('[data-count]');
  if (counters.length && !self.reduce) {
    var t0 = performance.now();
    counters.forEach(function (c) { c.textContent = '0' + c.getAttribute('data-suf'); });
    (function step(now) {
      var p = Math.min(1, (now - t0) / 2000), e = 1 - Math.pow(1 - p, 3);
      counters.forEach(function (c) { c.textContent = Math.round(+c.getAttribute('data-count') * e) + c.getAttribute('data-suf'); });
      if (p < 1) requestAnimationFrame(step);
    })(t0);
  }

  /* Rotating words */
  var rws = $$('.rw');
  if (rws.length > 1 && !self.reduce) {
    var wi = 0;
    setInterval(function () {
      var prev = wi; wi = (wi + 1) % rws.length;
      rws.forEach(function (w, i) { w.classList.toggle('on', i === wi); w.classList.toggle('out', i === prev); });
    }, 2200);
  }

  /* Tagline word reveal */
  var tag = $('#tagline'), tws = tag ? $$('.tw', tag) : [];
  function updateWords() {
    if (!tag) return;
    var vh = window.innerHeight || 800, r = tag.getBoundingClientRect();
    var start = vh * 0.85, end = vh * 0.35;
    var p = Math.min(1, Math.max(0, (start - r.top) / (start - end + r.height * 0.5)));
    var a = Math.round(p * tws.length);
    tws.forEach(function (w, i) { w.classList.toggle('on', i < a); });
  }
  if (tag && !self.reduce) {
    var raf = 0;
    var onScroll = function () { if (raf) return; raf = requestAnimationFrame(function () { raf = 0; updateWords(); }); };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    updateWords();
  }

  /* Services tabs */
  var tabs = $$('[data-tab]');
  function pick(i) {
    tabs.forEach(function (t, n) {
      var on = n === i;
      t.classList.toggle('on', on); t.setAttribute('aria-selected', on ? 'true' : 'false');
      var p = doc.getElementById('panel-' + n); if (p) p.hidden = !on;
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { pick(i); });
    t.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        var n = (i + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length;
        pick(n); tabs[n].focus(); e.preventDefault();
      }
    });
  });

  /* Inquiry form */
  var form = $('#inq');
  if (form) {
    var f = function (id) { return doc.getElementById(id); };
    var setErr = function (id, msg) {
      var input = f(id), p = f(id + '-err');
      input.classList.toggle('err', !!msg); input.setAttribute('aria-invalid', msg ? 'true' : 'false');
      if (p) { p.textContent = msg || ''; p.hidden = !msg; }
    };
    ['f-name', 'f-purpose'].forEach(function (id) { f(id).addEventListener('input', function () { setErr(id, ''); }); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var name = f('f-name').value.trim(), purpose = f('f-purpose').value.trim();
      var ok = true;
      if (!name) { setErr('f-name', 'Enter your name so we know who to reply to.'); ok = false; }
      if (!purpose) { setErr('f-purpose', 'Tell us briefly what you need help with.'); ok = false; }
      if (!ok) { (name ? f('f-purpose') : f('f-name')).focus(); return; }
      var body = 'Name: ' + name + '\nOrganization: ' + f('f-org').value.trim() + '\nDesignation: ' + f('f-des').value.trim() + '\nPurpose: ' + purpose;
      f('mail-link').href = 'mailto:info@saptanga.com?subject=' + encodeURIComponent('Inquiry from ' + name) + '&body=' + encodeURIComponent(body);
      f('sent-name').textContent = name;
      f('form-wrap').hidden = true; f('sent-wrap').hidden = false;
    });
    var edit = f('edit-btn');
    if (edit) edit.addEventListener('click', function () { f('sent-wrap').hidden = true; f('form-wrap').hidden = false; f('f-name').focus(); });
  }

  /* REC clock */
  function startClock() {
    var sec = 0, els = $$('.tc');
    setInterval(function () {
      sec++;
      var t = ('0' + Math.floor(sec / 60) % 60).slice(-2) + ':' + ('0' + sec % 60).slice(-2);
      els.forEach(function (e) { e.textContent = t; });
    }, 1000);
  }

  /* Hero scene */
  function initHero() {

    var c = document.getElementById('hero-cv');
    if (!c || !c.getContext) return;
    var ctx = c.getContext('2d');
    var W = 0, H = 0, crowd = [], bubbles = [], flashes = [];
    var person = function (p, t) {
      var s = p.s, bob = self.reduce ? 0 : Math.sin(t / 1000 * p.sp + p.ph) * 3 * s;
      var x = p.x, y = p.by + bob;
      ctx.fillStyle = p.col;
      ctx.beginPath();
      ctx.moveTo(x - 17 * s, y + 70 * s);
      ctx.lineTo(x - 17 * s, y + 26 * s);
      ctx.quadraticCurveTo(x - 17 * s, y + 13 * s, x, y + 13 * s);
      ctx.quadraticCurveTo(x + 17 * s, y + 13 * s, x + 17 * s, y + 26 * s);
      ctx.lineTo(x + 17 * s, y + 70 * s);
      ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.arc(x, y, 9 * s, 0, Math.PI * 2); ctx.fill();
      var up = self.reduce ? (p.arm > 0.75 ? 1 : 0) : Math.sin(t / 1500 * p.sp + p.ph * 2);
      if (p.arm > 0.72 && up > 0.25) {
        var lift = Math.min(1, (up - 0.25) / 0.6), hx = x + (p.left ? -20 : 20) * s, hy = y + 16 * s - 34 * s * lift;
        ctx.strokeStyle = p.col; ctx.lineWidth = 6 * s; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(x + (p.left ? -13 : 13) * s, y + 20 * s); ctx.lineTo(hx, hy); ctx.stroke();
        if (p.phone) {
          var glow = self.reduce ? 0.85 : 0.6 + 0.35 * Math.sin(t / 180 + p.ph);
          ctx.fillStyle = 'rgba(246,243,236,' + glow.toFixed(2) + ')';
          ctx.fillRect(hx - 4 * s, hy - 16 * s, 9 * s, 14 * s);
        }
      }
    };
    var bubble = function (b) {
      var a = Math.max(0, Math.min(1, b.life * 1.6));
      ctx.globalAlpha = W < 700 ? a * 0.6 : a;
      var w = 34, h = 24, x = b.x - w / 2, y = b.y - h / 2, r = 8;
      ctx.fillStyle = b.k === 0 ? '#34C77B' : (b.k === 1 ? '#F6F3EC' : '#F9C309');
      ctx.beginPath();
      ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r);
      ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
      ctx.lineTo(x + 10, y + h); ctx.lineTo(x + 4, y + h + 6); ctx.lineTo(x + 5, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y);
      ctx.fill();
      ctx.strokeStyle = '#0D254C'; ctx.fillStyle = '#0D254C'; ctx.lineWidth = 2; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      if (b.k === 0) { ctx.beginPath(); ctx.moveTo(b.x - 9, b.y); ctx.lineTo(b.x - 5, b.y + 4); ctx.lineTo(b.x + 1, b.y - 3); ctx.moveTo(b.x - 2, b.y); ctx.lineTo(b.x + 2, b.y + 4); ctx.lineTo(b.x + 9, b.y - 3); ctx.stroke(); }
      else if (b.k === 1) { for (var d = -1; d <= 1; d++) { ctx.beginPath(); ctx.arc(b.x + d * 7, b.y, 2, 0, Math.PI * 2); ctx.fill(); } }
      else { ctx.beginPath(); ctx.moveTo(b.x, b.y + 6); ctx.bezierCurveTo(b.x - 10, b.y - 1, b.x - 6, b.y - 9, b.x, b.y - 3); ctx.bezierCurveTo(b.x + 6, b.y - 9, b.x + 10, b.y - 1, b.x, b.y + 6); ctx.fill(); }
      ctx.globalAlpha = 1;
    };
    var size = function () {
      W = c.clientWidth; H = c.clientHeight;
      var D = Math.min(window.devicePixelRatio || 1, W < 700 ? 1 : 1.5);
      c.width = Math.round(W * D); c.height = Math.round(H * D);
      ctx.setTransform(D, 0, 0, D, 0, 0);
      var k = Math.max(0.8, Math.min(1.45, W / 950));
      var rows = [{ off: 190, s: 0.62, col: '#1E3A6B', gap: 30 }, { off: 150, s: 0.8, col: '#17325F', gap: 38 }, { off: 104, s: 1.02, col: '#081834', gap: 48 }];
      crowd = [];
      rows.forEach(function (r) {
        var g = r.gap * k;
        for (var x = -g / 2; x < W + g; x += g) {
          crowd.push({ x: x + (Math.random() - 0.5) * g * 0.45, by: H - r.off * Math.min(k, 1.1) + (Math.random() - 0.5) * 6, s: r.s * k * (0.88 + Math.random() * 0.24), col: r.col,
            ph: Math.random() * 6.28, sp: 0.7 + Math.random() * 1.1, arm: Math.random(), left: Math.random() < 0.4, phone: Math.random() < 0.45 });
        }
      });
      bubbles = []; flashes = [];
      if (self.reduce) {
        for (var i = 0; i < 6; i++) bubbles.push({ x: W * (0.55 + Math.random() * 0.4), y: H * (0.35 + Math.random() * 0.3), k: i % 3, life: 0.8 });
        draw(0);
      }
    };
    var draw = function (t) {
      ctx.clearRect(0, 0, W, H);
      var sx = [0.22, 0.5, 0.78];
      for (var i = 0; i < 3; i++) {
        var a = ((self.reduce || W < 700) ? 0 : Math.sin(t / 2600 + i * 2.1) * 0.28) + (i - 1) * 0.12;
        var x0 = W * sx[i], len = H * 1.15, spread = 0.13;
        ctx.fillStyle = i === 1 ? 'rgba(249,195,9,0.07)' : 'rgba(246,243,236,0.045)';
        ctx.beginPath(); ctx.moveTo(x0, -10);
        ctx.lineTo(x0 + Math.sin(a - spread) * len, Math.cos(a - spread) * len);
        ctx.lineTo(x0 + Math.sin(a + spread) * len, Math.cos(a + spread) * len);
        ctx.closePath(); ctx.fill();
      }
      ctx.fillStyle = 'rgba(246,243,236,0.35)';
      for (var j = 0; j < (W < 700 ? 0 : 40); j++) { var px = (j * 97.3) % W, py = (j * 53.7) % (H * 0.6); ctx.globalAlpha = 0.15 + 0.15 * Math.sin(t / 900 + j); ctx.fillRect(px, py, 1.5, 1.5); }
      ctx.globalAlpha = 1;
      for (var n = 0; n < crowd.length; n++) person(crowd[n], t);
      if (!self.reduce) {
        if (Math.random() < (W < 700 ? 0.03 : 0.05)) flashes.push({ x: Math.random() * W, y: H * (0.68 + Math.random() * 0.2), life: 1 });
        var spawnMin = W < 700 ? 0.7 : 0.64;
        if (Math.random() < (W < 700 ? 0.02 : 0.035)) bubbles.push({ x: W * (spawnMin + Math.random() * (0.97 - spawnMin)), y: H - 190, k: Math.floor(Math.random() * 3), life: 1, v: 0.45 + Math.random() * 0.5, dx: (Math.random() - 0.5) * 0.3 });
      }
      for (var f = flashes.length - 1; f >= 0; f--) {
        var fl = flashes[f];
        ctx.fillStyle = 'rgba(255,255,255,' + (fl.life * 0.9).toFixed(2) + ')';
        ctx.beginPath(); ctx.arc(fl.x, fl.y, 2 + 6 * (1 - fl.life), 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = 'rgba(255,255,255,' + (fl.life * 0.6).toFixed(2) + ')'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(fl.x - 12 * fl.life, fl.y); ctx.lineTo(fl.x + 12 * fl.life, fl.y); ctx.moveTo(fl.x, fl.y - 12 * fl.life); ctx.lineTo(fl.x, fl.y + 12 * fl.life); ctx.stroke();
        fl.life -= 0.06; if (fl.life <= 0) flashes.splice(f, 1);
      }
      for (var q = bubbles.length - 1; q >= 0; q--) {
        var b = bubbles[q];
        if (!self.reduce) { b.y -= b.v; b.x += b.dx; b.life = Math.max(0, (b.y - (H - 190 - (W < 700 ? 160 : H * 0.55))) / (W < 700 ? 160 : H * 0.55)); }
        bubble(b);
        if (b.life <= 0) bubbles.splice(q, 1);
      }
    };
    size();
    var lastW = window.innerWidth;
    var onRs = function () { if (Math.abs(window.innerWidth - lastW) > 4) { lastW = window.innerWidth; size(); } };

    window.addEventListener('resize', onRs);
    if (!self.reduce) {
      var onScreen = true, lastT = 0;
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; }, { threshold: 0 }).observe(c);
      }
      var loop = function (t) {
        var minGap = W < 700 ? 42 : 15;
        if (!document.hidden && onScreen && t - lastT >= minGap) { lastT = t; draw(t); }
        requestAnimationFrame(loop);
      };
      requestAnimationFrame(loop);
    }

  }
  initHero();
})();
