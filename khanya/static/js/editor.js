// A plain text box that behaves enough like a code editor, and keeps a draft in this tab only.

export function editor(box, key, starter) {
  let leaving = false;
  const save = () => { try { sessionStorage.setItem(key, box.value); } catch { /* private window */ } };
  try { box.value = sessionStorage.getItem(key) ?? box.value; } catch { /* private window */ }
  box.addEventListener('input', save);
  box.addEventListener('keydown', event => {
    if (event.key === 'Escape') { leaving = true; return; }
    if (event.key === 'Tab' && !event.shiftKey && !leaving && !event.isComposing) {
      event.preventDefault();
      box.setRangeText('    ', box.selectionStart, box.selectionEnd, 'end');
      save();
    } else if (event.key !== 'Tab' && event.key !== 'Shift') leaving = false;
  });
  return {
    get value() { return box.value; },
    get unchanged() { return box.value.trim() === starter.trim(); },
    reset() { box.value = starter; try { sessionStorage.removeItem(key); } catch { /* private window */ } box.focus(); },
  };
}
