// Trang gửi công ty: vẽ ba hình 3D vào đúng chỗ rồi mới cho in. Máy không vẽ được 3D thì bỏ hình, chữ và số vẫn đủ.
(function (root) {
  'use strict';
  const paper = document.querySelector('[data-firm]'), button = document.querySelector('[data-firm-print]'), line = document.querySelector('[data-firm-told]');
  if (!paper || !button) return;
  const boxes = [...paper.querySelectorAll('[data-shot]')], told = text => { line.textContent = text; }, ready = text => { button.disabled = false; told(text); };
  button.addEventListener('click', () => root.print());
  if (!boxes.length) { ready(''); return; }
  root.StrokeMechanism.shots(paper.dataset.firm, boxes.map(box => ({scene: box.dataset.shot, disease: box.dataset.shot})), told).then(made => {
    boxes.forEach((box, i) => { const img = new Image(); img.src = made[i]; img.alt = `Hình 3D: ${box.dataset.name}`; box.append(img); });
    ready('');
  }).catch(() => { boxes.forEach(box => box.classList.add('is-none')); ready('Máy này không vẽ được hình 3D. Chữ và số vẫn đủ để in.'); });
})(window);
