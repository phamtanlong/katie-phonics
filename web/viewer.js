// Sách lật trang: mỗi .leaf là một trang A5 (148×210 mm), thư viện page-flip lo hiệu ứng lật.
// Trang được dàn ở kích thước gốc rồi thu/phóng bằng transform theo cỡ trang thật (--s).
(() => {
  const PW = (148 / 25.4) * 96;
  const PH = (210 / 25.4) * 96;
  const RATIO = PW / PH;
  const stage = document.getElementById('stage');
  const book = document.getElementById('book');
  const leaves = book.querySelectorAll('.leaf');
  const n = leaves.length;
  const pg = document.getElementById('pg');
  const jump = document.getElementById('jump');

  // ── kích thước: tự tính để sách vừa khít vùng hiển thị (không bị thanh điều khiển che) ──
  const fit = () => {
    const cs = getComputedStyle(stage);
    const aw = stage.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const ah = stage.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    const one = Math.min(aw, ah * RATIO);
    const two = Math.min(aw / 2, ah * RATIO);
    const land = two >= one * 0.8; // 2 trang khi mỗi trang không nhỏ đi quá nhiều
    const pw = Math.floor(land ? two : one);
    return { land, pw, ph: Math.floor(pw / RATIO) };
  };
  const applySize = (f) => {
    book.style.width = `${f.land ? 2 * f.pw : f.pw}px`;
    book.style.height = `${f.ph}px`;
  };
  const mode = fit();
  applySize(mode);
  // đăng ký TRƯỚC page-flip để kích thước sách cập nhật trước khi thư viện tính lại
  window.addEventListener('resize', () => {
    const f = fit();
    if (f.land !== mode.land) location.reload(); // đổi 1 trang ↔ 2 trang (xoay máy): dựng lại, giữ #trang-N
    else applySize(f);
  });

  const fromHash = () => {
    const m = location.hash.match(/trang-(\d+)/);
    return m ? Math.min(n, Math.max(1, +m[1])) - 1 : null;
  };

  const pf = new St.PageFlip(book, {
    width: PW,
    height: PH,
    size: 'stretch',
    // page-flip chọn chế độ 1 trang khi khung < 2 × minWidth
    minWidth: mode.land ? 1 : 100000,
    maxWidth: 100000,
    minHeight: 1,
    maxHeight: 100000,
    autoSize: false,
    showCover: true,
    usePortrait: true,
    mobileScrollSupport: false,
    maxShadowOpacity: 0.35,
    flippingTime: 650,
    startPage: fromHash() ?? 0,
  });

  const scale = () => {
    const r = pf.getBoundsRect();
    if (r && r.pageWidth) book.style.setProperty('--s', r.pageWidth / PW);
  };

  const show = (i) => {
    const land = pf.getOrientation() === 'landscape';
    if (land && i > 0 && i < n - 1) {
      const left = i % 2 ? i : i - 1; // bìa đứng riêng, sau đó là các cặp (1,2), (3,4)…
      pg.textContent = `Trang ${left + 1}–${Math.min(left + 2, n)} / ${n}`;
    } else {
      pg.textContent = `Trang ${i + 1} / ${n}`;
    }
    history.replaceState(null, '', `#trang-${i + 1}`);
    let sel = 0; // mục cuối cùng không vượt quá trang đang mở
    const last = i + 1 + (land && i % 2 ? 1 : 0);
    for (let k = 0; k < jump.options.length; k++) if (+jump.options[k].value <= last) sel = k;
    jump.selectedIndex = sel;
  };

  pf.on('init', (e) => {
    scale();
    show(e.data.page);
  });
  pf.on('flip', (e) => show(e.data));
  pf.loadFromHTML(leaves);
  window.addEventListener('resize', () => requestAnimationFrame(scale));

  // ── điều hướng ──
  for (const id of ['prev', 'mprev']) document.getElementById(id)?.addEventListener('click', () => pf.flipPrev());
  for (const id of ['next', 'mnext']) document.getElementById(id)?.addEventListener('click', () => pf.flipNext());
  jump.addEventListener('change', () => pf.flip(+jump.value - 1));
  // mục lục và chip bài học là liên kết #trang-N
  window.addEventListener('hashchange', () => {
    const i = fromHash();
    if (i !== null && i !== pf.getCurrentPageIndex()) pf.flip(i);
  });
  document.addEventListener('keydown', (e) => {
    if (e.target.closest('select')) return;
    if (e.target.closest('.say') && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      say(e.target.closest('.say'));
    } else if (e.key === 'ArrowRight' || e.key === 'PageDown') pf.flipNext();
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') pf.flipPrev();
    else if (e.key === 'Home') pf.flip(0);
    else if (e.key === 'End') pf.flip(n - 1);
  });

  // ── phát âm: bấm vào ô từ / câu "Đọc thử" có data-say ──
  const voice = document.getElementById('voice');
  if (voice) {
    const saved = localStorage.getItem('kp-voice');
    if (saved && [...voice.options].some((o) => o.value === saved)) voice.value = saved;
    voice.addEventListener('change', () => localStorage.setItem('kp-voice', voice.value));
  }
  const player = new Audio();
  let playing = null;
  const stop = () => {
    playing?.classList.remove('playing');
    playing = null;
  };
  const say = (el) => {
    stop();
    playing = el;
    el.classList.add('playing');
    player.src = `audio/${voice ? voice.value : 'ava'}/${el.dataset.say}.mp3`;
    player.play().catch(stop);
  };
  player.addEventListener('ended', stop);
  // trang có thể là bản sao do page-flip tạo ra, nên bắt sự kiện ở document
  document.addEventListener('click', (e) => {
    const el = e.target.closest('.say');
    if (el) {
      e.preventDefault();
      say(el);
    }
  });
})();
