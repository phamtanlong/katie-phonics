// Sách lật trang: mỗi .leaf là một trang A5 (148×210 mm), thư viện page-flip lo hiệu ứng lật.
// Trang được dàn ở kích thước gốc rồi thu/phóng bằng transform theo cỡ trang thật (--s).
(() => {
  const PW = (148 / 25.4) * 96;
  const PH = (210 / 25.4) * 96;
  const book = document.getElementById('book');
  const leaves = book.querySelectorAll('.leaf');
  const n = leaves.length;
  const pg = document.getElementById('pg');
  const jump = document.getElementById('jump');

  const fromHash = () => {
    const m = location.hash.match(/trang-(\d+)/);
    return m ? Math.min(n, Math.max(1, +m[1])) - 1 : null;
  };

  const pf = new St.PageFlip(book, {
    width: PW,
    height: PH,
    size: 'stretch',
    minWidth: 240,
    maxWidth: 2000,
    minHeight: 340,
    maxHeight: 2800,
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
  pf.on('changeOrientation', () => {
    scale();
    show(pf.getCurrentPageIndex());
  });
  pf.loadFromHTML(leaves);

  // page-flip tự tính lại kích thước khi đổi cỡ cửa sổ; sau đó cập nhật tỉ lệ nội dung
  window.addEventListener('resize', () => requestAnimationFrame(scale));

  document.getElementById('prev').addEventListener('click', () => pf.flipPrev());
  document.getElementById('next').addEventListener('click', () => pf.flipNext());
  jump.addEventListener('change', () => pf.flip(+jump.value - 1));
  // mục lục và chip bài học là liên kết #trang-N
  window.addEventListener('hashchange', () => {
    const i = fromHash();
    if (i !== null && i !== pf.getCurrentPageIndex()) pf.flip(i);
  });
  document.addEventListener('keydown', (e) => {
    if (e.target === jump) return;
    if (e.key === 'ArrowRight' || e.key === 'PageDown') pf.flipNext();
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') pf.flipPrev();
    else if (e.key === 'Home') pf.flip(0);
    else if (e.key === 'End') pf.flip(n - 1);
  });
})();
