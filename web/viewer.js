// Sách trên web: mỗi .leaf là một trang A5 (148 mm rộng); trang bài học dài hơn A5 nên cả trang cuộn dọc.
// Hiện 1 trang (điện thoại) hoặc 2 trang cạnh nhau (màn hình rộng); mọi nút điều hướng nằm ở thanh trên cùng.
(() => {
  const PW = (148 / 25.4) * 96;
  const RATIO = 148 / 210;
  const MIN_PW = 360; // trang không nhỏ hơn mức này chỉ vì màn hình thấp (xoay ngang): cuộn thay vì thu nhỏ
  const bar = document.querySelector('.bar');
  const stage = document.getElementById('stage');
  const book = document.getElementById('book');
  const leaves = [...book.querySelectorAll('.leaf')];
  const n = leaves.length;
  const pg = document.getElementById('pg');
  const jump = document.getElementById('jump');
  const prevBtn = document.getElementById('prev');
  const nextBtn = document.getElementById('next');
  const { prev: prevVol, next: nextVol } = document.body.dataset;

  // ── kích thước: trang khổ A5 vừa khít chiều cao màn hình; 2 trang khi mỗi trang không nhỏ đi quá nhiều ──
  let land = false;
  const fit = () => {
    const cs = getComputedStyle(stage);
    const aw = stage.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const ah = window.innerHeight - bar.offsetHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    const h = Math.max(ah * RATIO, MIN_PW);
    const one = Math.min(aw, h);
    const two = Math.min(aw / 2, h);
    land = two >= one * 0.8;
    book.style.setProperty('--s', Math.floor(land ? two : one) / PW);
  };

  // ── trang đang mở ──
  let cur = -1;
  // bìa đứng riêng, sau đó là các cặp (1,2), (3,4)… như sách mở
  const first = (i) => (land && i > 0 ? i - ((i + 1) % 2) : i);
  const shown = (i) => (land && i > 0 && i + 1 < n ? [i, i + 1] : [i]);

  const show = (i, dir = 0) => {
    i = first(Math.min(n - 1, Math.max(0, i)));
    const vis = shown(i);
    leaves.forEach((lf, k) => {
      lf.hidden = !vis.includes(k);
      lf.classList.toggle('spread', vis.length === 2);
    });
    book.classList.remove('turn-next', 'turn-prev');
    if (dir) {
      void book.offsetWidth; // chạy lại hiệu ứng
      book.classList.add(dir > 0 ? 'turn-next' : 'turn-prev');
    }
    const last = vis[vis.length - 1];
    pg.textContent = vis.length === 2 ? `Trang ${i + 1}–${last + 1} / ${n}` : `Trang ${i + 1} / ${n}`;
    prevBtn.disabled = i === 0 && !prevVol;
    nextBtn.disabled = last === n - 1 && !nextVol;
    history.replaceState(null, '', `#trang-${i + 1}`);
    let sel = 0; // mục cuối cùng không vượt quá trang đang mở
    for (let k = 0; k < jump.options.length; k++) if (+jump.options[k].value <= last + 1) sel = k;
    jump.selectedIndex = sel;
    if (i !== cur && cur !== -1) window.scrollTo(0, 0);
    cur = i;
  };

  const step = (d) => {
    if (d > 0) {
      const last = shown(cur).at(-1);
      if (last < n - 1) show(last + 1, 1);
      else if (nextVol) location.href = nextVol;
    } else if (cur > 0) show(first(cur - 1), -1);
    else if (prevVol) location.href = prevVol;
  };

  const fromHash = () => {
    if (location.hash === '#cuoi') return n - 1;
    const m = location.hash.match(/trang-(\d+)/);
    return m ? +m[1] - 1 : null;
  };

  fit();
  show(fromHash() ?? 0);
  window.addEventListener('resize', () => {
    const was = land;
    fit();
    if (land !== was) show(cur); // đổi 1 trang ↔ 2 trang (xoay máy)
  });

  // ── điều hướng ──
  prevBtn.addEventListener('click', () => step(-1));
  nextBtn.addEventListener('click', () => step(1));
  jump.addEventListener('change', () => {
    const i = +jump.value - 1;
    show(i, Math.sign(i - cur));
  });
  // mục lục và chip bài học là liên kết #trang-N
  window.addEventListener('hashchange', () => {
    const i = fromHash();
    if (i !== null) show(i, Math.sign(i - cur));
  });
  document.addEventListener('keydown', (e) => {
    if (e.target.closest('select') || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.closest('.say') && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      say(e.target.closest('.say'));
    } else if (e.key === 'ArrowRight') step(1);
    else if (e.key === 'ArrowLeft') step(-1);
  });
  // vuốt ngang để sang trang; vuốt dọc để cuộn như bình thường
  let touch = null;
  stage.addEventListener('touchstart', (e) => {
    touch = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now() } : null;
  }, { passive: true });
  stage.addEventListener('touchend', (e) => {
    if (!touch || e.touches.length) return;
    const dx = e.changedTouches[0].clientX - touch.x;
    const dy = e.changedTouches[0].clientY - touch.y;
    const quick = Date.now() - touch.t < 800;
    touch = null;
    if (quick && Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy) && (window.visualViewport?.scale ?? 1) <= 1.01) {
      step(dx < 0 ? 1 : -1);
    }
  }, { passive: true });

  // ── phát âm (giọng Jenny): bấm vào ô từ / câu "Đọc thử" có data-say ──
  // Dùng Web Audio thay cho <audio>: Safari không phát được <audio> lấy từ bộ nhớ offline (service worker).
  const AC = window.AudioContext || window.webkitAudioContext;
  if (navigator.audioSession) navigator.audioSession.type = 'playback'; // iOS 17+: vẫn kêu khi gạt chế độ im lặng
  let ctx = null;
  let src = null;
  let playing = null;
  const buffers = new Map();
  const load = (slug) => {
    if (!buffers.has(slug)) {
      buffers.set(slug, fetch(`audio/${slug}.mp3`)
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(r.status)))
        .then((b) => new Promise((ok, no) => ctx.decodeAudioData(b, ok, no))));
    }
    return buffers.get(slug);
  };
  const stop = () => {
    if (src) {
      src.onended = null;
      try { src.stop(); } catch { /* đã dừng */ }
      src = null;
    }
    playing?.classList.remove('playing');
    playing = null;
  };
  const say = (el) => {
    if (!ctx) {
      ctx = new AC();
      const blank = ctx.createBufferSource(); // mở khoá âm thanh ngay trong lần chạm đầu (iOS)
      blank.buffer = ctx.createBuffer(1, 1, 22050);
      blank.connect(ctx.destination);
      blank.start(0);
    }
    if (ctx.state !== 'running') ctx.resume();
    stop();
    playing = el;
    el.classList.add('playing');
    const slug = el.dataset.say;
    load(slug).then((buf) => {
      if (playing !== el) return;
      src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      src.onended = () => playing === el && stop();
      src.start(0);
    }).catch(() => {
      buffers.delete(slug);
      if (playing === el) stop();
    });
  };
  book.addEventListener('click', (e) => {
    const el = e.target.closest('.say');
    if (el) {
      e.preventDefault();
      say(el);
    }
  });
})();
