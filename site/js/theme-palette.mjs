export function palette() {
  const root = document.documentElement;
  const style = getComputedStyle(root);
  const read = name => style.getPropertyValue(`--${name}`).trim();
  return {
    light: root.dataset.theme === 'light',
    plot: read('plot'),
    ink: read('ink'),
    muted: read('muted'),
    grid: read('plot-grid'),
    accent: read('accent'),
    warm: read('warm'),
    scene: read('scene'),
  };
}
