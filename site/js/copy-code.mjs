const status = document.querySelector('.guide [role=status]');
for (const button of document.querySelectorAll('[data-copy]')) {
  const code = button.closest('.example').querySelector('code');
  let reset;
  button.addEventListener('click', async () => {
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = 'Copied';
      status.textContent = 'Code copied to clipboard.';
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(code);
      button.textContent = 'Selected · copy manually';
      status.textContent = 'Clipboard unavailable. Copy the selected text manually.';
    }
    reset = setTimeout(() => {
      button.textContent = 'Copy';
      status.textContent = '';
    }, 2500);
  });
}
