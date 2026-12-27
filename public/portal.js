'use strict';

const form = document.querySelector('form');
const box = form.elements.agree;
box.checked = false;
if (document.body.dataset.state === 'ready') {
  box.addEventListener('change', () => {
    if (box.checked) form.requestSubmit();
  });
  form.addEventListener('submit', () => {
    form.querySelector('.feedback').textContent = '已提交下载请求。如需再次下载，请刷新页面。';
    window.setTimeout(() => { box.disabled = true; }, 0);
  });
}

const instruction = document.querySelector('#instruction');
const copied = document.querySelector('#copied');
document.querySelector('#copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(instruction.textContent);
    copied.textContent = '指令已复制';
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren(instruction);
    copied.textContent = '请复制选中的文字';
  }
});
